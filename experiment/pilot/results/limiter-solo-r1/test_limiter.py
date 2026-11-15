import threading
import unittest

from limiter import Limiter


class ConstructionTests(unittest.TestCase):
    def test_invalid_limit(self):
        for bad in (0, -1, True, False, 1.5, "2", None):
            with self.assertRaises(ValueError):
                Limiter(bad, 10)

    def test_invalid_window(self):
        for bad in (0, -1, True, False, float("inf"), float("-inf"),
                    float("nan"), "10", None):
            with self.assertRaises(ValueError):
                Limiter(1, bad)

    def test_valid_construction(self):
        Limiter(1, 10)
        Limiter(1, 0.5)
        Limiter(3, 2)


class CallValidationTests(unittest.TestCase):
    def test_invalid_key(self):
        limiter = Limiter(1, 10)
        for bad in ("", 5, None, b"a", ["a"]):
            with self.assertRaises(ValueError):
                limiter.allow(bad, 0)

    def test_invalid_now(self):
        limiter = Limiter(1, 10)
        for bad in (True, False, float("inf"), float("-inf"),
                    float("nan"), "5", None):
            with self.assertRaises(ValueError):
                limiter.allow("a", bad)

    def test_invalid_call_leaves_state_unchanged(self):
        limiter = Limiter(1, 10)
        self.assertTrue(limiter.allow("a", 0))
        with self.assertRaises(ValueError):
            limiter.allow("", 1)
        with self.assertRaises(ValueError):
            limiter.allow("a", float("nan"))
        # The accepted event at t=0 is still the only one for the key.
        self.assertFalse(limiter.allow("a", 5))


class WindowTests(unittest.TestCase):
    def test_boundary_expiry(self):
        limiter = Limiter(1, 10)
        self.assertTrue(limiter.allow("a", 0))
        # 0 > 9 - 10 = -1, so the event is still live.
        self.assertFalse(limiter.allow("a", 9))
        # now - window == event time: expired exactly at the boundary.
        self.assertTrue(limiter.allow("a", 10))

    def test_float_window(self):
        limiter = Limiter(1, 0.5)
        self.assertTrue(limiter.allow("a", 0))
        self.assertFalse(limiter.allow("a", 0.4))
        self.assertTrue(limiter.allow("a", 0.5))

    def test_denied_adds_no_events(self):
        limiter = Limiter(1, 10)
        self.assertTrue(limiter.allow("a", 0))
        self.assertFalse(limiter.allow("a", 1))
        self.assertFalse(limiter.allow("a", 9))
        # If denied calls had added events, the event at t=9 would still
        # be in the window at now=10 and this call would be denied.
        self.assertTrue(limiter.allow("a", 10))

    def test_denied_does_not_reset_history(self):
        limiter = Limiter(2, 10)
        self.assertTrue(limiter.allow("a", 0))
        self.assertTrue(limiter.allow("a", 1))
        self.assertFalse(limiter.allow("a", 2))
        self.assertFalse(limiter.allow("a", 9))
        self.assertTrue(limiter.allow("a", 10))
        self.assertTrue(limiter.allow("a", 11))


class MonotonicTests(unittest.TestCase):
    def test_decreasing_raises(self):
        limiter = Limiter(5, 10)
        self.assertTrue(limiter.allow("a", 5))
        with self.assertRaises(ValueError):
            limiter.allow("a", 4)
        # Equal is fine, and the failed call added no event.
        self.assertTrue(limiter.allow("a", 5))
        self.assertTrue(limiter.allow("a", 6))

    def test_decreasing_after_denied_raises(self):
        limiter = Limiter(1, 10)
        self.assertTrue(limiter.allow("a", 5))
        self.assertFalse(limiter.allow("a", 7))
        with self.assertRaises(ValueError):
            limiter.allow("a", 6)

    def test_failed_call_does_not_advance_clock(self):
        limiter = Limiter(5, 10)
        self.assertTrue(limiter.allow("a", 5))
        with self.assertRaises(ValueError):
            limiter.allow("a", 1)
        with self.assertRaises(ValueError):
            limiter.allow("a", float("nan"))
        # Neither failed call updated the key's last timestamp.
        self.assertTrue(limiter.allow("a", 5))
        self.assertTrue(limiter.allow("a", 6))

    def test_keys_have_independent_clocks(self):
        limiter = Limiter(5, 10)
        self.assertTrue(limiter.allow("a", 9))
        self.assertTrue(limiter.allow("b", 1))
        self.assertTrue(limiter.allow("a", 10))
        self.assertTrue(limiter.allow("b", 2))

    def test_huge_int_now_is_finite(self):
        limiter = Limiter(1, 10)
        self.assertTrue(limiter.allow("a", 10 ** 400))


class ConcurrencyTests(unittest.TestCase):
    def test_concurrent_same_key_never_exceeds_limit(self):
        limiter = Limiter(5, 1000)
        worker_count = 8
        per_thread = 20
        barrier = threading.Barrier(worker_count)
        accepted = []
        lock = threading.Lock()

        def worker():
            barrier.wait()
            local = sum(1 for _ in range(per_thread) if limiter.allow("a", 0))
            with lock:
                accepted.append(local)

        threads = [threading.Thread(target=worker) for _ in range(worker_count)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        self.assertEqual(sum(accepted), 5)

    def test_concurrent_bursts_across_expiry(self):
        # Two concurrent bursts for one key, separated by a barrier so
        # timestamps never decrease: burst at t=0 fills the limit, burst
        # at t=10 (window 5) starts with an empty window.
        limiter = Limiter(3, 5)
        workers = 6
        start = threading.Barrier(workers)
        after_first = threading.Barrier(workers)
        first = []
        second = []
        lock = threading.Lock()

        def worker():
            start.wait()
            r1 = limiter.allow("a", 0)
            after_first.wait()
            r2 = limiter.allow("a", 10)
            with lock:
                first.append(r1)
                second.append(r2)

        threads = [threading.Thread(target=worker) for _ in range(workers)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        self.assertEqual(sum(first), 3)
        self.assertEqual(sum(second), 3)


if __name__ == "__main__":
    unittest.main()
