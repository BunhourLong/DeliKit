import math
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor

from limiter import Limiter


class HeldOutTests(unittest.TestCase):
    def test_invalid_constructor(self):
        for limit, window in [(True, 1), (0, 1), (-1, 1), (1.5, 1), (1, 0),
                              (1, -1), (1, True), (1, math.inf), (1, math.nan),
                              (1, "1")]:
            with self.subTest(limit=limit, window=window), self.assertRaises(ValueError):
                Limiter(limit, window)

    def test_invalid_inputs_do_not_change_state(self):
        limiter = Limiter(1, 10)
        self.assertTrue(limiter.allow("a", 1))
        for key, now in [("", 2), (None, 2), (12, 2), ("a", True),
                         ("a", math.inf), ("a", math.nan), ("a", "3")]:
            with self.subTest(key=key, now=now), self.assertRaises(ValueError):
                limiter.allow(key, now)
        self.assertFalse(limiter.allow("a", 2))

    def test_exact_boundary_and_denied_requests(self):
        limiter = Limiter(1, 5)
        self.assertTrue(limiter.allow("a", 1))
        self.assertFalse(limiter.allow("a", 5))
        self.assertTrue(limiter.allow("a", 6))

    def test_float_subtraction_boundary(self):
        limiter = Limiter(1, 0.2)
        self.assertTrue(limiter.allow("a", 1.0))
        self.assertTrue(limiter.allow("a", 1.2))

    def test_equal_time(self):
        limiter = Limiter(2, 1)
        self.assertTrue(limiter.allow("a", 1))
        self.assertTrue(limiter.allow("a", 1))
        self.assertFalse(limiter.allow("a", 1))

    def test_large_finite_integers(self):
        large = 10 ** 400
        limiter = Limiter(1, large)
        self.assertTrue(limiter.allow("a", large))
        self.assertFalse(limiter.allow("a", large + 1))
        self.assertTrue(limiter.allow("a", 2 * large))

    def test_large_integer_with_float_window(self):
        large = 10 ** 400
        limiter = Limiter(1, 0.5)
        self.assertTrue(limiter.allow("a", -large))
        self.assertFalse(limiter.allow("a", -large))
        self.assertTrue(limiter.allow("a", -large + 1))
        self.assertTrue(limiter.allow("b", large))
        self.assertFalse(limiter.allow("b", large))
        self.assertTrue(limiter.allow("b", large + 1))

    def test_denial_advances_time_without_recording_event(self):
        limiter = Limiter(1, 10)
        self.assertTrue(limiter.allow("a", 1))
        self.assertFalse(limiter.allow("a", 5))
        with self.assertRaises(ValueError):
            limiter.allow("a", 4)
        self.assertTrue(limiter.allow("a", 11))

    def test_decrease_rejected_even_after_expiry(self):
        limiter = Limiter(1, 2)
        self.assertTrue(limiter.allow("a", 1))
        self.assertTrue(limiter.allow("a", 10))
        with self.assertRaises(ValueError):
            limiter.allow("a", 5)
        self.assertFalse(limiter.allow("a", 10))

    def test_per_key_clocks(self):
        limiter = Limiter(1, 2)
        self.assertTrue(limiter.allow("a", 100))
        self.assertTrue(limiter.allow("b", -100))
        self.assertFalse(limiter.allow("a", 100))
        self.assertFalse(limiter.allow("b", -100))

    def test_thread_safety(self):
        limiter = Limiter(3, 10)
        barrier = threading.Barrier(30)

        def attempt(_):
            barrier.wait(timeout=10)
            return limiter.allow("a", 1)

        with ThreadPoolExecutor(max_workers=30) as pool:
            results = list(pool.map(attempt, range(30)))
        self.assertEqual(sum(results), 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
