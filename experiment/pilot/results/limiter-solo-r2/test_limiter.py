import math
import threading
import unittest

from limiter import Limiter


class ConstructionTests(unittest.TestCase):
    def test_valid(self):
        Limiter(1, 1)
        Limiter(3, 0.5)

    def test_invalid_limit(self):
        for bad in (0, -1, 1.5, True, False, "2", None):
            with self.assertRaises(ValueError):
                Limiter(bad, 10)

    def test_invalid_window(self):
        for bad in (0, -1, True, False, "10", None, math.inf, -math.inf, math.nan):
            with self.assertRaises(ValueError):
                Limiter(2, bad)


class AllowValidationTests(unittest.TestCase):
    def test_invalid_key(self):
        limiter = Limiter(1, 10)
        for bad in ("", 1, None, b"a"):
            with self.assertRaises(ValueError):
                limiter.allow(bad, 0)

    def test_invalid_now(self):
        limiter = Limiter(1, 10)
        for bad in (True, False, "1", None, math.inf, -math.inf, math.nan):
            with self.assertRaises(ValueError):
                limiter.allow("a", bad)

    def test_invalid_call_leaves_state_unchanged(self):
        limiter = Limiter(1, 10)
        self.assertTrue(limiter.allow("a", 0))
        with self.assertRaises(ValueError):
            limiter.allow("", 1)
        # The valid budget is still consumed by the accepted event only.
        self.assertFalse(limiter.allow("a", 1))
        self.assertTrue(limiter.allow("a", 10))


class SlidingWindowTests(unittest.TestCase):
    def test_expiry_boundary(self):
        # Events at or before now - window are expired at time now.
        limiter = Limiter(2, 10)
        self.assertTrue(limiter.allow("a", 0))
        self.assertTrue(limiter.allow("a", 5))
        self.assertFalse(limiter.allow("a", 6))
        # At now=14, cutoff is 4: event 0 (<= 4) expires, event 5 (> 4)
        # survives, leaving room for one accept.
        self.assertTrue(limiter.allow("a", 14))
        # At now=14.5, cutoff is 4.5: events 5 and 14 both survive, so the
        # window is full again. This shows event 5 was still alive at 14.5.
        self.assertFalse(limiter.allow("a", 14.5))
        # At now=15, cutoff is 5: event 5 is at the cutoff (<= 5) and
        # expires, freeing a slot.
        self.assertTrue(limiter.allow("a", 15))
        # At now=15.5, cutoff is 5.5: events 14 and 15 both survive.
        self.assertFalse(limiter.allow("a", 15.5))

    def test_denied_requests_never_add_events(self):
        limiter = Limiter(1, 10)
        self.assertTrue(limiter.allow("a", 0))
        self.assertFalse(limiter.allow("a", 5))
        self.assertFalse(limiter.allow("a", 6))
        # Only the accepted event at 0 exists, so 10 works.
        self.assertTrue(limiter.allow("a", 10))

    def test_keys_are_independent(self):
        limiter = Limiter(1, 10)
        self.assertTrue(limiter.allow("a", 5))
        self.assertTrue(limiter.allow("b", 1))
        self.assertFalse(limiter.allow("a", 6))
        self.assertFalse(limiter.allow("b", 2))


class TimestampOrderTests(unittest.TestCase):
    def test_equal_timestamps_allowed(self):
        limiter = Limiter(3, 10)
        self.assertTrue(limiter.allow("a", 5))
        self.assertTrue(limiter.allow("a", 5))
        self.assertTrue(limiter.allow("a", 5))
        self.assertFalse(limiter.allow("a", 5))

    def test_decreasing_timestamp_raises(self):
        limiter = Limiter(5, 10)
        self.assertTrue(limiter.allow("a", 5))
        with self.assertRaises(ValueError):
            limiter.allow("a", 4)

    def test_decreasing_after_denied_call_raises(self):
        limiter = Limiter(1, 10)
        self.assertTrue(limiter.allow("a", 5))
        self.assertFalse(limiter.allow("a", 7))
        with self.assertRaises(ValueError):
            limiter.allow("a", 6)

    def test_decreasing_call_leaves_state_unchanged(self):
        limiter = Limiter(2, 10)
        self.assertTrue(limiter.allow("a", 5))
        self.assertTrue(limiter.allow("a", 6))
        with self.assertRaises(ValueError):
            limiter.allow("a", 4)
        # State is as if the bad call never happened: two accepted events
        # at 5 and 6, so a valid later call is denied until they expire.
        self.assertFalse(limiter.allow("a", 7))
        self.assertTrue(limiter.allow("a", 15))

    def test_unrelated_keys_use_unrelated_timestamps(self):
        limiter = Limiter(1, 10)
        self.assertTrue(limiter.allow("a", 10))
        self.assertTrue(limiter.allow("b", 1))
        self.assertTrue(limiter.allow("c", 3))


class ThreadSafetyTests(unittest.TestCase):
    def test_concurrent_calls_respect_limit(self):
        limit = 5
        limiter = Limiter(limit, 1000)
        barrier = threading.Barrier(50)
        results = []
        lock = threading.Lock()

        def worker():
            barrier.wait()
            local = [limiter.allow("k", 0) for _ in range(10)]
            with lock:
                results.extend(local)

        threads = [threading.Thread(target=worker) for _ in range(50)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        accepted = sum(results)
        self.assertEqual(accepted, limit)
        self.assertEqual(len(results), 500)

    def test_concurrent_mixed_keys(self):
        limiter = Limiter(3, 100)
        keys = ["a", "b", "c"]
        results = {k: [] for k in keys}
        lock = threading.Lock()

        def worker(index):
            key = keys[index % len(keys)]
            ok = limiter.allow(key, 0)
            with lock:
                results[key].append(ok)

        threads = [threading.Thread(target=worker, args=(i,)) for i in range(30)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        for key in keys:
            self.assertEqual(sum(results[key]), 3)


if __name__ == "__main__":
    unittest.main()
