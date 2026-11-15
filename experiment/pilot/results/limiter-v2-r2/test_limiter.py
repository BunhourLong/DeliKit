"""Tests for Limiter, covering the full numbered case list."""

import math
import numbers
import threading
import unittest
from fractions import Fraction

from limiter import Limiter


class _CustomReal(numbers.Real):
    """A Real that is neither a Rational nor a float.

    Implements the full abstract method set of ``numbers.Real`` so it is
    ABC-registered; verified: isinstance(x, Real) is True while
    isinstance(x, Rational) and isinstance(x, float) are False, and
    ``float(x)`` succeeds (so it survives float-based finiteness checks).
    """

    def __init__(self, value):
        self._value = value

    def __float__(self):
        return float(self._value)

    @property
    def real(self):
        return self

    @property
    def imag(self):
        return 0

    def __hash__(self):
        return hash(self._value)

    def __eq__(self, other):
        return isinstance(other, _CustomReal) and self._value == other._value

    def __lt__(self, other):
        return self._value < other

    def __le__(self, other):
        return self._value <= other

    def __abs__(self):
        return _CustomReal(abs(self._value))

    def __neg__(self):
        return _CustomReal(-self._value)

    def __pos__(self):
        return _CustomReal(+self._value)

    def __add__(self, other):
        return NotImplemented

    def __radd__(self, other):
        return NotImplemented

    def __sub__(self, other):
        return NotImplemented

    def __rsub__(self, other):
        return NotImplemented

    def __mul__(self, other):
        return NotImplemented

    def __rmul__(self, other):
        return NotImplemented

    def __truediv__(self, other):
        return NotImplemented

    def __rtruediv__(self, other):
        return NotImplemented

    def __floordiv__(self, other):
        return NotImplemented

    def __rfloordiv__(self, other):
        return NotImplemented

    def __mod__(self, other):
        return NotImplemented

    def __rmod__(self, other):
        return NotImplemented

    def __pow__(self, other):
        return NotImplemented

    def __rpow__(self, other):
        return NotImplemented

    def __trunc__(self):
        return int(self._value)

    def __floor__(self):
        return int(self._value)

    def __ceil__(self):
        return int(self._value)

    def __round__(self, ndigits=None):
        return round(self._value, ndigits)


class CustomRealABCProperties(unittest.TestCase):
    """Guard the test double itself before it is used below."""

    def test_custom_real_is_real_but_not_rational_or_float(self):
        for value in (0, 1, -1):
            sample = _CustomReal(value)
            self.assertIsInstance(sample, numbers.Real)
            self.assertNotIsInstance(sample, numbers.Rational)
            self.assertNotIsInstance(sample, float)
            self.assertNotIsInstance(sample, int)
            self.assertEqual(float(sample), float(value))


# Construction (cases 1-6)
class ConstructionTests(unittest.TestCase):
    def test_zero_and_negative_limit(self):
        for limit in (0, -1):
            with self.assertRaises(ValueError):
                Limiter(limit, 10)

    def test_bool_limit_and_bool_window(self):
        with self.assertRaises(ValueError):
            Limiter(True, 10)
        for window in (True, False):
            with self.assertRaises(ValueError):
                Limiter(1, window)

    def test_float_limit_rejected(self):
        with self.assertRaises(ValueError):
            Limiter(2.9, 10)
        with self.assertRaises(ValueError):  # decided reading: 2.0 too
            Limiter(2.0, 10)

    def test_wrong_types_raise_value_error_not_type_error(self):
        for limit, window in (("2", 10), (None, 10), (1, "10"), (1, None)):
            with self.assertRaises(ValueError):
                Limiter(limit, window)

    def test_non_finite_window_rejected(self):
        for window in (float("nan"), float("inf"), float("-inf")):
            with self.assertRaises(ValueError):
                Limiter(1, window)

    def test_non_positive_window_rejected(self):
        for window in (0, 0.0, -1, -0.5):
            with self.assertRaises(ValueError):
                Limiter(1, window)

    def test_custom_real_window_rejected(self):
        # A numbers.Real that is neither Rational nor float must be
        # rejected as invalid (ValueError), never a TypeError.
        with self.assertRaises(ValueError):
            Limiter(1, _CustomReal(1))

    def test_valid_constructions(self):
        for window in (10, 0.5, Fraction(1, 2), 10**400):
            Limiter(1, window)  # must not raise
        Limiter(10**400, 10**400)


# allow() validation (cases 7-9)
class AllowValidationTests(unittest.TestCase):
    def test_bad_keys(self):
        limiter = Limiter(1, 10)
        for key in ("", 1, True):
            with self.assertRaises(ValueError):
                limiter.allow(key, 0)

    def test_bad_now_values(self):
        limiter = Limiter(1, 10)
        bad = (float("nan"), float("inf"), float("-inf"), True, False, "5")
        for now in bad:
            with self.assertRaises(ValueError):
                limiter.allow("a", now)

    def test_state_unchanged_after_rejected_now(self):
        limiter = Limiter(1, 10)
        self.assertIs(limiter.allow("a", 0), True)
        with self.assertRaises(ValueError):
            limiter.allow("a", float("inf"))
        # A corrupted floor (inf) would make this call raise instead.
        self.assertIs(limiter.allow("a", 0), False)

    def test_custom_real_now_rejected_without_state_change(self):
        limiter = Limiter(1, 10)
        with self.assertRaises(ValueError):  # never TypeError
            limiter.allow("a", _CustomReal(0))
        # The rejected call must not have created a record or a floor.
        self.assertNotIn("a", limiter._records)
        self.assertIs(limiter.allow("a", 0), True)

    def test_rejected_fresh_call_creates_no_record(self):
        limiter = Limiter(1, 10)
        with self.assertRaises(ValueError):
            limiter.allow("z", float("nan"))
        self.assertNotIn("z", limiter._records)
        self.assertIs(limiter.allow("z", 0), True)


# Window semantics (cases 10-14)
class WindowTests(unittest.TestCase):
    def test_event_still_live_just_before_expiry(self):
        limiter = Limiter(1, 10)
        self.assertIs(limiter.allow("a", 0), True)
        self.assertIs(limiter.allow("a", 9.999), False)

    def test_event_expired_at_boundary(self):
        limiter = Limiter(1, 10)
        self.assertIs(limiter.allow("a", 0), True)
        self.assertIs(limiter.allow("a", 10), True)

    def test_fractional_window(self):
        limiter = Limiter(1, 0.5)
        self.assertIs(limiter.allow("a", 0.0), True)
        self.assertIs(limiter.allow("a", 0.499), False)
        self.assertIs(limiter.allow("a", 0.5), True)

    def test_strictly_fewer_than_limit_and_partial_expiry(self):
        limiter = Limiter(2, 10)
        self.assertIs(limiter.allow("a", 0), True)
        self.assertIs(limiter.allow("a", 1), True)
        self.assertIs(limiter.allow("a", 2), False)
        self.assertIs(limiter.allow("a", 3), False)
        # Event 0 expired (0 == now - window), event 1 still live: 1 < 2.
        self.assertIs(limiter.allow("a", 10), True)

    def test_denied_requests_never_add_events(self):
        limiter = Limiter(1, 10)
        self.assertIs(limiter.allow("a", 0), True)
        self.assertIs(limiter.allow("a", 9), False)
        # A stored denied event at 9 would still be live at 10.
        self.assertIs(limiter.allow("a", 10), True)
        self.assertIs(limiter.allow("a", 10.001), False)  # only event 10


# Equal/decreasing timestamps (cases 15-21)
class TimestampTests(unittest.TestCase):
    def test_equal_timestamps_counted_separately(self):
        limiter = Limiter(2, 10)
        self.assertIs(limiter.allow("a", 3), True)
        self.assertIs(limiter.allow("a", 3), True)
        self.assertIs(limiter.allow("a", 3), False)

    def test_equal_after_denied_is_denial_not_error(self):
        limiter = Limiter(1, 10)
        self.assertIs(limiter.allow("a", 3), True)
        self.assertIs(limiter.allow("a", 3), False)

    def test_decreasing_raises_and_state_unchanged(self):
        limiter = Limiter(1, 10)
        self.assertIs(limiter.allow("a", 5), True)
        with self.assertRaises(ValueError):
            limiter.allow("a", 4)
        self.assertIs(limiter.allow("a", 15), True)  # event 5 expired
        self.assertIs(limiter.allow("a", 15.001), False)  # only event 15

    def test_floor_persists_after_all_events_expire(self):
        limiter = Limiter(1, 1)
        self.assertIs(limiter.allow("a", 100), True)
        with self.assertRaises(ValueError):
            limiter.allow("a", 50)  # event 100 is long expired, floor is not

    def test_denied_call_advances_floor(self):
        # CASE 19 NOTE: the case claims allow("a", 15) -> True because
        # "event 0 expired", but with window 1000 the cutoff at now=15
        # is 15 - 1000 = -985, so event 0 is still live and the call
        # must be denied (R4). Asserted as False below; recovery is
        # shown once the event truly expires.
        limiter = Limiter(1, 1000)
        self.assertIs(limiter.allow("a", 0), True)
        self.assertIs(limiter.allow("a", 10), False)
        with self.assertRaises(ValueError):
            limiter.allow("a", 5)  # below floor set by the denied call
        self.assertIs(limiter.allow("a", 15), False)  # event 0 still live
        self.assertIs(limiter.allow("a", 1001), True)  # now event 0 expired

    def test_rejected_call_does_not_change_floor(self):
        limiter = Limiter(1, 10)
        self.assertIs(limiter.allow("a", 5), True)
        with self.assertRaises(ValueError):
            limiter.allow("a", 3)
        with self.assertRaises(ValueError):
            limiter.allow("a", 4)  # floor is still 5

    def test_nan_never_recorded_as_floor(self):
        limiter = Limiter(1, 10)
        self.assertIs(limiter.allow("a", 5), True)
        with self.assertRaises(ValueError):
            limiter.allow("a", float("nan"))
        # A nan floor would fail this monotonicity check (4 < nan is False).
        with self.assertRaises(ValueError):
            limiter.allow("a", 4)


# Per-key independence (cases 22-24)
class KeyIndependenceTests(unittest.TestCase):
    def test_unrelated_timestamps_per_key(self):
        limiter = Limiter(1, 1000)
        self.assertIs(limiter.allow("a", 5), True)
        self.assertIs(limiter.allow("b", 1), True)
        with self.assertRaises(ValueError):
            limiter.allow("a", 4)
        self.assertIs(limiter.allow("b", 2), False)  # b's event is live
        with self.assertRaises(ValueError):
            limiter.allow("b", 0)  # b's own floor is 1

    def test_trailing_space_key_is_distinct(self):
        limiter = Limiter(1, 10)
        self.assertIs(limiter.allow("a", 0), True)
        self.assertIs(limiter.allow("a ", 0), True)

    def test_keys_have_separate_limits(self):
        limiter = Limiter(1, 10)
        self.assertIs(limiter.allow("a", 0), True)
        self.assertIs(limiter.allow("b", 0), True)
        self.assertIs(limiter.allow("a", 1), False)
        self.assertIs(limiter.allow("b", 1), False)


# Fresh limiter, huge values, exact return type (case 24-25)
class MiscTests(unittest.TestCase):
    def test_fresh_limiter_accepts_first_event(self):
        self.assertIs(Limiter(1, 10).allow("a", 0), True)

    def test_huge_int_now_and_window_no_overflow(self):
        limiter = Limiter(1, 1.5)
        self.assertIs(limiter.allow("a", 10**400), True)
        self.assertIs(limiter.allow("a", 10**400), False)

    def test_returns_exactly_true_or_false(self):
        limiter = Limiter(1, 10)
        outcome = limiter.allow("a", 0)
        self.assertTrue(outcome is True or outcome is False)
        outcome = limiter.allow("a", 1)
        self.assertTrue(outcome is True or outcome is False)


# Concurrency (cases 26-27)
class ConcurrencyTests(unittest.TestCase):
    def test_same_key_threads_accept_exactly_limit(self):
        limiter = Limiter(5, 10**6)
        thread_count = 64
        barrier = threading.Barrier(thread_count)
        results = []
        results_lock = threading.Lock()

        def worker():
            barrier.wait()
            outcome = limiter.allow("k", 0.0)
            with results_lock:
                results.append(outcome)

        threads = [threading.Thread(target=worker) for _ in range(thread_count)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        self.assertEqual(len(results), thread_count)
        for outcome in results:
            self.assertIsInstance(outcome, bool)  # exactly True or False
        # Window 10**6 means nothing expires: a correct limiter accepts
        # exactly 5, not fewer and not more.
        self.assertEqual(sum(results), 5)
        self.assertIs(limiter.allow("k", 0.0), False)

    def test_mixed_keys_each_key_accepts_exactly_limit(self):
        limiter = Limiter(2, 10**6)
        keys = ("a", "b", "c", "d")
        threads_per_key = 8
        barrier = threading.Barrier(len(keys) * threads_per_key)
        counts = dict.fromkeys(keys, 0)
        counts_lock = threading.Lock()

        def worker(key):
            barrier.wait()
            outcome = limiter.allow(key, 0.0)
            with counts_lock:
                if outcome:
                    counts[key] += 1

        threads = [
            threading.Thread(target=worker, args=(key,))
            for key in keys
            for _ in range(threads_per_key)
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        self.assertEqual(counts, dict.fromkeys(keys, 2))


if __name__ == "__main__":
    unittest.main()
