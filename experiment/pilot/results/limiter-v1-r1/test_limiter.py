"""Tests for the sliding-window rate limiter in limiter.py."""

import math
import threading
import unittest
from limiter import Limiter


class ConstructionValidationTests(unittest.TestCase):
    def test_valid_construction(self):
        Limiter(1, 1)
        Limiter(2, 10)
        Limiter(1000000, 0.5)
        Limiter(3, 2.5)

    def test_limit_must_be_positive_int(self):
        for bad in (0, -1, 2.0, 2.5, "3", None, float("inf"), True, False):
            with self.subTest(limit=bad):
                with self.assertRaises(ValueError):
                    Limiter(bad, 10)

    def test_window_must_be_positive_finite_number(self):
        for bad in (
            0,
            -1,
            -0.5,
            float("inf"),
            float("-inf"),
            float("nan"),
            "10",
            None,
            True,
            False,
        ):
            with self.subTest(window=bad):
                with self.assertRaises(ValueError):
                    Limiter(2, bad)


    def test_huge_int_window_and_now_are_finite(self):
        huge = 10**400  # finite int that overflows float conversion
        limiter = Limiter(2, huge)
        self.assertTrue(limiter.allow("a", 0))
        self.assertTrue(limiter.allow("a", 1))
        # At now == huge the event at 0 is expired, the one at 1 is not,
        # so this call is accepted.
        self.assertTrue(limiter.allow("a", huge))
        limiter2 = Limiter(1, 10)
        self.assertTrue(limiter2.allow("a", huge))
        with self.assertRaises(ValueError):
            limiter2.allow("a", huge - 1)


class CallValidationTests(unittest.TestCase):
    def test_key_must_be_nonempty_string(self):
        limiter = Limiter(1, 10)
        for bad in ("", None, 123, b"a", ["a"], 3.5):
            with self.subTest(key=bad):
                with self.assertRaises(ValueError):
                    limiter.allow(bad, 0)

    def test_now_must_be_finite_number(self):
        limiter = Limiter(1, 10)
        for bad in (
            True,
            False,
            float("nan"),
            float("inf"),
            float("-inf"),
            "1",
            None,
            [1],
        ):
            with self.subTest(now=bad):
                with self.assertRaises(ValueError):
                    limiter.allow("a", bad)

    def test_invalid_calls_do_not_change_state(self):
        limiter = Limiter(1, 10)
        with self.assertRaises(ValueError):
            limiter.allow("", 0)
        with self.assertRaises(ValueError):
            limiter.allow("a", float("nan"))
        with self.assertRaises(ValueError):
            limiter.allow("a", True)
        # As if the invalid calls never happened.
        self.assertTrue(limiter.allow("a", 5))
        self.assertFalse(limiter.allow("a", 6))
        self.assertTrue(limiter.allow("b", 100))

    def test_invalid_now_does_not_advance_high_water_mark(self):
        limiter = Limiter(1, 10)
        self.assertTrue(limiter.allow("a", 5))
        with self.assertRaises(ValueError):
            limiter.allow("a", float("inf"))
        # The invalid call left the high-water mark at 5: a later call at
        # 16 must still be accepted (a poisoned mark would reject it).
        self.assertFalse(limiter.allow("a", 5))
        self.assertTrue(limiter.allow("a", 16))


class ExpiryTests(unittest.TestCase):
    def test_event_exactly_at_now_minus_window_is_expired(self):
        limiter = Limiter(1, 10)
        self.assertTrue(limiter.allow("a", 0))
        # Event at 0 is exactly at now - window: expired.
        self.assertTrue(limiter.allow("a", 10))

    def test_event_just_inside_window_is_counted(self):
        limiter = Limiter(1, 10)
        self.assertTrue(limiter.allow("a", 1))
        # 1 > 10.999 - 10, still inside the window.
        self.assertFalse(limiter.allow("a", 10.999))

    def test_float_window_boundary(self):
        limiter = Limiter(1, 0.5)
        self.assertTrue(limiter.allow("a", 0.0))
        self.assertFalse(limiter.allow("a", 0.4))
        self.assertTrue(limiter.allow("a", 0.5))

    def test_older_events_expire_first(self):
        limiter = Limiter(2, 10)
        self.assertTrue(limiter.allow("a", 0))
        self.assertTrue(limiter.allow("a", 5))
        self.assertFalse(limiter.allow("a", 7))
        # At 11, event at 0 expired, event at 5 remains.
        self.assertTrue(limiter.allow("a", 11))
        self.assertFalse(limiter.allow("a", 14))


class DeniedDoesNotRecordTests(unittest.TestCase):
    def test_denied_calls_add_no_events(self):
        limiter = Limiter(1, 10)
        self.assertTrue(limiter.allow("a", 0))
        self.assertFalse(limiter.allow("a", 1))
        self.assertFalse(limiter.allow("a", 2))
        # Only the event at 0 exists, so 10 frees the slot.
        self.assertTrue(limiter.allow("a", 10))
        self.assertFalse(limiter.allow("a", 11))

    def test_denial_on_one_key_does_not_affect_another(self):
        limiter = Limiter(1, 10)
        self.assertTrue(limiter.allow("a", 0))
        self.assertFalse(limiter.allow("a", 1))
        self.assertTrue(limiter.allow("b", 1))
        self.assertFalse(limiter.allow("b", 2))


class PerKeyIndependenceTests(unittest.TestCase):
    def test_keys_have_separate_histories_and_clocks(self):
        limiter = Limiter(1, 10)
        self.assertTrue(limiter.allow("a", 100))
        self.assertTrue(limiter.allow("b", 0))
        self.assertFalse(limiter.allow("a", 101))
        self.assertFalse(limiter.allow("b", 5))
        self.assertTrue(limiter.allow("c", -50))


class MonotonicTimestampTests(unittest.TestCase):
    def test_equal_timestamps_are_allowed(self):
        limiter = Limiter(2, 10)
        self.assertTrue(limiter.allow("a", 5))
        self.assertTrue(limiter.allow("a", 5))

    def test_decreasing_timestamp_after_allowed_call(self):
        limiter = Limiter(10, 5)
        self.assertTrue(limiter.allow("a", 5))
        with self.assertRaises(ValueError):
            limiter.allow("a", 4)
        # State unchanged: the slot is still there.
        self.assertTrue(limiter.allow("a", 5))
        self.assertTrue(limiter.allow("a", 6))

    def test_decreasing_timestamp_after_denied_call(self):
        limiter = Limiter(1, 10)
        self.assertTrue(limiter.allow("a", 0))
        self.assertFalse(limiter.allow("a", 1))  # denied, mark moves to 1
        with self.assertRaises(ValueError):
            limiter.allow("a", 0.5)
        # State unchanged: still denied at 1.
        self.assertFalse(limiter.allow("a", 1))

    def test_decreasing_check_applies_even_when_call_would_be_denied(self):
        limiter = Limiter(1, 10)
        self.assertTrue(limiter.allow("a", 0))
        self.assertFalse(limiter.allow("a", 5))
        with self.assertRaises(ValueError):
            limiter.allow("a", 3)

    def test_other_keys_unaffected_by_decreasing_error(self):
        limiter = Limiter(1, 10)
        self.assertTrue(limiter.allow("a", 5))
        with self.assertRaises(ValueError):
            limiter.allow("a", 4)
        self.assertTrue(limiter.allow("b", 0))


class ThreadSafetyTests(unittest.TestCase):
    def test_concurrent_same_key_never_exceeds_limit(self):
        limit = 3
        threads_count = 16
        calls_per_thread = 200
        limiter = Limiter(limit, 10)
        barrier = threading.Barrier(threads_count)
        results = []
        results_lock = threading.Lock()

        def worker():
            local = 0
            barrier.wait()
            for _ in range(calls_per_thread):
                # Equal timestamps are legal, so a shared `now` is safe.
                if limiter.allow("k", 0):
                    local += 1
            with results_lock:
                results.append(local)

        threads = [
            threading.Thread(target=worker) for _ in range(threads_count)
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=30)

        self.assertFalse(any(t.is_alive() for t in threads))
        self.assertEqual(len(results), threads_count)
        # Exactly `limit` accepts, never more, despite concurrent calls.
        self.assertEqual(sum(results), limit)


if __name__ == "__main__":
    unittest.main()
