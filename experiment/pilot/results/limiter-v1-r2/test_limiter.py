import threading
import unittest

from limiter import Limiter


class ConstructionTests(unittest.TestCase):
    def test_valid(self):
        self.assertTrue(Limiter(1, 10))
        self.assertTrue(Limiter(3, 0.5))
        self.assertTrue(Limiter(2, 1e9))

    def test_invalid_limit(self):
        for bad in (0, -1, True, False, 2.5, "3", None):
            with self.assertRaises(ValueError):
                Limiter(bad, 10)

    def test_invalid_window(self):
        for bad in (0, -1, True, False, float("inf"), float("-inf"),
                    float("nan"), "10", None):
            with self.assertRaises(ValueError):
                Limiter(1, bad)


class CallValidationTests(unittest.TestCase):
    def test_invalid_key(self):
        limiter = Limiter(1, 10)
        for bad in ("", 1, None, b"a"):
            with self.assertRaises(ValueError):
                limiter.allow(bad, 1)

    def test_invalid_now(self):
        limiter = Limiter(1, 10)
        for bad in (True, False, float("inf"), float("-inf"),
                    float("nan"), "1", None):
            with self.assertRaises(ValueError):
                limiter.allow("a", bad)

    def test_invalid_now_does_not_move_the_clock(self):
        limiter = Limiter(1, 10)
        with self.assertRaises(ValueError):
            limiter.allow("a", float("inf"))
        # last was not set to inf: a smaller valid now must not raise a
        # monotonicity error and must behave per the untouched clock.
        self.assertTrue(limiter.allow("a", 5))
        with self.assertRaises(ValueError):
            limiter.allow("a", float("nan"))
        # last is still 5: a decreasing call must still raise, not slide
        # past a wrongly recorded nan.
        with self.assertRaises(ValueError):
            limiter.allow("a", 4)

    def test_invalid_call_leaves_state_unchanged(self):
        limiter = Limiter(1, 10)
        with self.assertRaises(ValueError):
            limiter.allow("a", float("nan"))
        # If the failed call had recorded anything, this would be denied.
        self.assertTrue(limiter.allow("a", 1))
        self.assertFalse(limiter.allow("a", 2))


class ExpiryTests(unittest.TestCase):
    def test_event_at_exactly_now_minus_window_is_expired(self):
        limiter = Limiter(1, 10)
        self.assertTrue(limiter.allow("a", 0))
        # t=0 is in-window iff 0 > now - 10, so at now=10 it has expired.
        self.assertTrue(limiter.allow("a", 10))
        # But at now=9.5 it is still in-window.
        limiter2 = Limiter(1, 10)
        self.assertTrue(limiter2.allow("a", 0))
        self.assertFalse(limiter2.allow("a", 9.5))

    def test_events_expire_individually(self):
        limiter = Limiter(2, 10)
        self.assertTrue(limiter.allow("a", 0))
        self.assertTrue(limiter.allow("a", 5))
        self.assertFalse(limiter.allow("a", 6))   # both in-window
        self.assertTrue(limiter.allow("a", 10))   # t=0 expires, t=5 stays
        self.assertFalse(limiter.allow("a", 12))  # t=5 still in-window
        self.assertTrue(limiter.allow("a", 15.5))  # t=5 expires at 15+


class DenialTests(unittest.TestCase):
    def test_denial_does_not_record(self):
        limiter = Limiter(1, 10)
        self.assertTrue(limiter.allow("a", 0))
        self.assertFalse(limiter.allow("a", 1))   # denied, no event
        self.assertFalse(limiter.allow("a", 9.5))  # t=0 still in-window
        self.assertTrue(limiter.allow("a", 10))   # t=0 expired -> allowed

    def test_denials_dont_accumulate(self):
        limiter = Limiter(1, 5)
        self.assertTrue(limiter.allow("a", 0))
        for t in range(1, 5):
            self.assertFalse(limiter.allow("a", t))
        self.assertTrue(limiter.allow("a", 5))  # t=0 expires exactly at now=5
        self.assertFalse(limiter.allow("a", 9))  # new event at t=5 in-window
        self.assertTrue(limiter.allow("a", 10))  # t=5 expires at now=10


class PerKeyTests(unittest.TestCase):
    def test_keys_are_independent(self):
        limiter = Limiter(1, 10)
        self.assertTrue(limiter.allow("a", 5))
        self.assertTrue(limiter.allow("b", 1))  # unrelated timestamps
        self.assertFalse(limiter.allow("a", 6))
        self.assertFalse(limiter.allow("b", 2))

    def test_monotonicity_tracked_per_key(self):
        limiter = Limiter(1, 10)
        self.assertTrue(limiter.allow("a", 5))
        self.assertTrue(limiter.allow("b", 1))  # lower than a's, but new key
        with self.assertRaises(ValueError):
            limiter.allow("b", 0.5)


class MonotonicTimestampTests(unittest.TestCase):
    def test_decreasing_timestamp_raises(self):
        limiter = Limiter(3, 10)
        self.assertTrue(limiter.allow("a", 5))
        self.assertTrue(limiter.allow("a", 5))  # equal is fine
        with self.assertRaises(ValueError):
            limiter.allow("a", 4)

    def test_decreasing_after_denial_raises(self):
        limiter = Limiter(1, 10)
        self.assertTrue(limiter.allow("a", 5))
        self.assertFalse(limiter.allow("a", 6))  # denied
        with self.assertRaises(ValueError):
            limiter.allow("a", 5.5)

    def test_decreasing_call_leaves_events_unchanged(self):
        limiter = Limiter(4, 10)
        self.assertTrue(limiter.allow("a", 0))
        self.assertTrue(limiter.allow("a", 100))
        with self.assertRaises(ValueError):
            limiter.allow("a", 50)
        # last is still 100, not the rejected 50: a call in between raises.
        with self.assertRaises(ValueError):
            limiter.allow("a", 99)
        # Per the original arithmetic at now=100.1: t=0 is expired, t=100 is
        # in-window. So 100.1, 101 and 105 are accepted, and the next call is
        # denied by the still-counted t=100 event (4 events = limit). If the
        # rejected call had purged or recorded anything, this sequence breaks.
        self.assertTrue(limiter.allow("a", 100.1))
        self.assertTrue(limiter.allow("a", 101))
        self.assertTrue(limiter.allow("a", 105))
        self.assertFalse(limiter.allow("a", 106))

    def test_decreasing_call_leaves_state_unchanged(self):
        limiter = Limiter(1, 10)
        self.assertTrue(limiter.allow("a", 5))
        self.assertFalse(limiter.allow("a", 6))
        with self.assertRaises(ValueError):
            limiter.allow("a", 5.5)
        # State after the failed call matches state before it: t=5 in-window,
        # so a valid later call is still denied and moves the clock forward.
        self.assertFalse(limiter.allow("a", 14.5))
        self.assertTrue(limiter.allow("a", 15.5))


class ExtremeNumericTests(unittest.TestCase):
    """Huge ints are valid finite numbers; only float conversion overflows."""

    def test_huge_int_now_does_not_raise_or_poison(self):
        limiter = Limiter(1, 10.0)
        self.assertTrue(limiter.allow("a", 10**400))
        # Consistent state, not poisoned: the event at 10**400 is still
        # in-window (window 10), so an equal timestamp is denied.
        self.assertFalse(limiter.allow("a", 10**400))

    def test_huge_int_now_still_enforces_monotonicity(self):
        limiter = Limiter(2, 10.0)
        self.assertTrue(limiter.allow("a", 10**400))
        with self.assertRaises(ValueError):
            limiter.allow("a", 5)

    def test_huge_int_window_does_not_raise(self):
        limiter = Limiter(1, 10**400)
        self.assertTrue(limiter.allow("a", 1.0))
        # The event at 1.0 stays in-window for an astronomically long time.
        self.assertFalse(limiter.allow("a", 2.0))


class ThreadSafetyTests(unittest.TestCase):
    def test_concurrent_burst_never_exceeds_limit(self):
        limiter = Limiter(5, 10)
        threads = 8
        calls_per_thread = 200
        barrier = threading.Barrier(threads)
        accepted_counts = []
        tally_lock = threading.Lock()

        def hammer():
            barrier.wait()
            accepted = 0
            for _ in range(calls_per_thread):
                if limiter.allow("k", 1):
                    accepted += 1
            with tally_lock:
                accepted_counts.append(accepted)

        threads_list = [
            threading.Thread(target=hammer) for _ in range(threads)
        ]
        for t in threads_list:
            t.start()
        for t in threads_list:
            t.join()

        # At the single timestamp used, exactly `limit` accepts may exist,
        # and every True returned must correspond to a recorded event.
        recorded = len(limiter._events["k"])
        self.assertLessEqual(recorded, 5)
        self.assertEqual(recorded, 5)
        self.assertEqual(sum(accepted_counts), recorded)

    def test_concurrent_different_keys(self):
        limiter = Limiter(2, 10)
        keys = [f"key{i}" for i in range(10)]
        barrier = threading.Barrier(len(keys))
        results = []
        lock = threading.Lock()

        def hammer(key):
            barrier.wait()
            accepted = sum(limiter.allow(key, 1) for _ in range(100))
            with lock:
                results.append((key, accepted))

        threads = [
            threading.Thread(target=hammer, args=(k,)) for k in keys
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        self.assertEqual(len(results), len(keys))
        for key, accepted in results:
            self.assertEqual(accepted, 2, key)


if __name__ == "__main__":
    unittest.main()
