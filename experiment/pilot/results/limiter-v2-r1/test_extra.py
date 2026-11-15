"""Extra tests for the sliding-window Limiter (requirements 1-11)."""

import threading
import unittest
from decimal import Decimal
from fractions import Fraction

from limiter import Limiter


class ConstructionTests(unittest.TestCase):
    def test_valid_construction(self):
        # C1: ints, floats, huge windows all valid.
        for limit, window in [(2, 10), (1, 0.5), (1, 10.0), (1, 10**9), (10**6, 1)]:
            with self.subTest(limit=limit, window=window):
                limiter = Limiter(limit, window)
                self.assertIs(limiter.allow("a", 0), True)

    def test_invalid_limit(self):
        # C2: limit must be a positive int, not a bool, not a float.
        for bad in [0, -1, True, False, 2.0, 2.5, "2", None, 1j, Decimal("2")]:
            with self.subTest(limit=bad):
                with self.assertRaises(ValueError):
                    Limiter(bad, 10)

    def test_invalid_window(self):
        # C2: window must be positive, finite, numeric, not a bool.
        for bad in [
            0, -1, True, False,
            float("inf"), float("-inf"), float("nan"),
            "1", None, 1j, Decimal("1.5"), Fraction(3, 2),
        ]:
            with self.subTest(window=bad):
                with self.assertRaises(ValueError):
                    Limiter(1, bad)


class AcceptDenyTests(unittest.TestCase):
    def test_public_behavior(self):
        # C3: mirrors test_public.test_limit_and_expiry.
        limiter = Limiter(2, 10)
        self.assertIs(limiter.allow("a", 0), True)
        self.assertIs(limiter.allow("a", 1), True)
        self.assertIs(limiter.allow("a", 2), False)
        self.assertIs(limiter.allow("a", 10), True)

    def test_expiry_boundary_exactly_window(self):
        # C4: event at exactly now - window is expired.
        limiter = Limiter(1, 10)
        self.assertIs(limiter.allow("a", 0), True)
        self.assertIs(limiter.allow("a", 10), True)

    def test_not_yet_expired(self):
        # C5: just inside the window is still denied.
        limiter = Limiter(1, 10)
        self.assertIs(limiter.allow("a", 0), True)
        self.assertIs(limiter.allow("a", 9.5), False)

        limiter = Limiter(1, 10)
        self.assertIs(limiter.allow("a", 10), True)
        self.assertIs(limiter.allow("a", 19.5), False)
        self.assertIs(limiter.allow("a", 20), True)

    def test_fractional_recovery(self):
        # C6: only events at or before now - window free capacity.
        limiter = Limiter(2, 10)
        self.assertIs(limiter.allow("a", 0), True)
        self.assertIs(limiter.allow("a", 1), True)
        self.assertIs(limiter.allow("a", 10), True)  # event@0 expired
        self.assertIs(limiter.allow("a", 10), False)

    def test_limit_one_equal_timestamp_denied_without_error(self):
        # C7: equal timestamps never raise; capacity still applies.
        limiter = Limiter(1, 10)
        self.assertIs(limiter.allow("a", 0), True)
        self.assertIs(limiter.allow("a", 0), False)
        self.assertIs(limiter.allow("a", 10), True)

    def test_equal_timestamps_at_capacity(self):
        # C8: repeated equal timestamps at capacity deny, never raise.
        limiter = Limiter(2, 10)
        self.assertIs(limiter.allow("a", 5), True)
        self.assertIs(limiter.allow("a", 5), True)
        self.assertIs(limiter.allow("a", 5), False)
        self.assertIs(limiter.allow("a", 5), False)

    def test_returns_exact_bools(self):
        # C9: True/False are the exact bool singletons.
        limiter = Limiter(1, 10)
        self.assertIs(limiter.allow("a", 0), True)
        self.assertIs(limiter.allow("a", 1), False)


class InvalidCallTests(unittest.TestCase):
    def test_invalid_key_no_state_change(self):
        # C10: bad key raises ValueError and records nothing.
        for bad in ["", 2, None, b"a"]:
            with self.subTest(key=bad):
                limiter = Limiter(1, 10)
                with self.assertRaises(ValueError):
                    limiter.allow(bad, 0)
                self.assertIs(limiter.allow("a", 0), True)

    def test_invalid_now_no_state_change(self):
        # C11: bad now raises ValueError and records nothing.
        for bad in [
            float("inf"), float("-inf"), float("nan"),
            True, False, "1", None, 1j, Decimal("1"),
        ]:
            with self.subTest(now=bad):
                limiter = Limiter(1, 10)
                with self.assertRaises(ValueError):
                    limiter.allow("a", bad)
                self.assertIs(limiter.allow("a", 0), True)

    def test_invalid_now_leaves_floor_unchanged(self):
        # C12: after an invalid now, the monotonic floor is untouched.
        limiter = Limiter(2, 10)
        self.assertIs(limiter.allow("a", 5), True)
        with self.assertRaises(ValueError):
            limiter.allow("a", float("nan"))
        self.assertIs(limiter.allow("a", 5), True)
        with self.assertRaises(ValueError):
            limiter.allow("a", 4)


class MonotonicityTests(unittest.TestCase):
    def test_decrease_raises_and_state_unchanged(self):
        # C13.
        limiter = Limiter(2, 10)
        self.assertIs(limiter.allow("a", 5), True)
        with self.assertRaises(ValueError):
            limiter.allow("a", 4)
        self.assertIs(limiter.allow("a", 5), True)

    def test_decrease_after_denial(self):
        # C14: floor includes denied calls.
        limiter = Limiter(1, 10)
        self.assertIs(limiter.allow("a", 5), True)
        self.assertIs(limiter.allow("a", 6), False)
        with self.assertRaises(ValueError):
            limiter.allow("a", 5)
        self.assertIs(limiter.allow("a", 6), False)

    def test_decrease_beats_capacity(self):
        # C15: decreasing now raises even when the key is at capacity.
        limiter = Limiter(1, 10)
        self.assertIs(limiter.allow("a", 5), True)
        with self.assertRaises(ValueError):
            limiter.allow("a", 3)

    def test_floor_survives_pruning(self):
        # C16: expiry prunes events, never lowers the floor.
        limiter = Limiter(1, 10)
        self.assertIs(limiter.allow("a", 0), True)
        self.assertIs(limiter.allow("a", 100), True)  # event@0 expired
        with self.assertRaises(ValueError):
            limiter.allow("a", 50)

    def test_equal_timestamps_repeated(self):
        # C17: many equal timestamps within capacity never raise.
        limiter = Limiter(3, 10)
        for _ in range(3):
            self.assertIs(limiter.allow("a", 5), True)
        for _ in range(3):
            self.assertIs(limiter.allow("a", 5), False)


class KeyTests(unittest.TestCase):
    def test_keys_independent_unrelated_timestamps(self):
        # C18: per-key histories; negative and huge nows are fine.
        # Note: ("b", 10**18) after ("b", -100) must be True (the -100 event
        # is expired, exactly like C16) — then a second call at the same now
        # is False because b is at limit. See report note on case C18.
        limiter = Limiter(1, 10)
        self.assertIs(limiter.allow("a", 100), True)
        self.assertIs(limiter.allow("b", -100), True)
        self.assertIs(limiter.allow("b", 10**18), True)
        self.assertIs(limiter.allow("b", 10**18), False)
        self.assertIs(limiter.allow("a", 101), False)
        self.assertIs(limiter.allow("a", 10**18), True)

    def test_cross_key_order_not_enforced(self):
        # C19: interleaved keys with unrelated timestamps raise nothing
        # (each key's own timestamps stay non-decreasing).
        limiter = Limiter(2, 10)
        self.assertIs(limiter.allow("a", 5), True)
        self.assertIs(limiter.allow("b", 0), True)
        self.assertIs(limiter.allow("c", -50), True)
        self.assertIs(limiter.allow("b", 2), True)
        self.assertIs(limiter.allow("a", 6), True)
        self.assertIs(limiter.allow("c", 10**18), True)
        # Capacity still applies per key, but equal timestamps never raise.
        self.assertIs(limiter.allow("a", 7), False)


class DenialTests(unittest.TestCase):
    def test_denials_record_nothing(self):
        # C20.
        limiter = Limiter(1, 10)
        self.assertIs(limiter.allow("a", 0), True)
        self.assertIs(limiter.allow("a", 1), False)
        self.assertIs(limiter.allow("a", 1), False)
        self.assertIs(limiter.allow("a", 10), True)  # only event@0 expired

    def test_denials_dont_extend_history_mixed_keys(self):
        # C24: requirement 3 (capacity within trailing window) and
        # requirement 7 (denied requests add no events) together.
        limiter = Limiter(2, 10)
        self.assertIs(limiter.allow("a", 0), True)
        self.assertIs(limiter.allow("a", 1), True)
        self.assertIs(limiter.allow("a", 2), False)
        self.assertIs(limiter.allow("a", 2), False)
        # If the denials@2 had been recorded, ("a", 10) would be False.
        self.assertIs(limiter.allow("a", 10), True)
        self.assertIs(limiter.allow("a", 10), False)

        self.assertIs(limiter.allow("b", 3), True)
        self.assertIs(limiter.allow("b", 4), True)
        # Both b events expire at 14 (3 <= 4 and 4 <= 4).
        self.assertIs(limiter.allow("b", 14), True)
        self.assertIs(limiter.allow("b", 15), True)
        self.assertIs(limiter.allow("b", 15), False)


class ExactArithmeticRegressionTests(unittest.TestCase):
    """Expiry comparison must be exact rational arithmetic: it can never
    overflow (huge int window + float now, or vice versa) and never rounds
    at large magnitudes."""

    def test_huge_int_window_float_now(self):
        # R1: Limiter(1, 10**400) is a valid construction; 1.5 - 10**400
        # must not raise OverflowError.
        limiter = Limiter(1, 10**400)
        self.assertIs(limiter.allow("a", 1.5), True)
        self.assertIs(limiter.allow("a", 1.5), False)
        # The 1.5 event is still inside (2 - 10**400, 2], so the key is
        # still at capacity. (The repair spec said True here, but its own
        # R4 asserts ("a", 1.5) again -> False "still at capacity"; a later
        # now cannot free that capacity. See report.)
        self.assertIs(limiter.allow("a", 2.0), False)

    def test_float_window_huge_int_now(self):
        # R2: 10**400 - 0.5 must not raise OverflowError.
        limiter = Limiter(1, 0.5)
        self.assertIs(limiter.allow("a", 10**400), True)
        self.assertIs(limiter.allow("a", 10**400), False)
        # 10**400 <= 10**400 + 1 - 0.5 exactly -> expired.
        self.assertIs(limiter.allow("a", 10**400 + 1), True)

    def test_large_magnitude_exactness(self):
        # R3: pins the implementation to exact arithmetic. Note int-int
        # arithmetic was already exact pre-repair, so this test passes both
        # before and after; it guards against any future float coercion:
        # at 10**17 the float spacing (ulp) is 16, so float arithmetic
        # rounds 10**17 - 1 up to 10**17 and would wrongly expire the
        # just-accepted event (second call True instead of False).
        limiter = Limiter(1, 1)
        self.assertIs(limiter.allow("a", 10**17), True)
        self.assertIs(limiter.allow("a", 10**17), False)  # event@now in (now-1, now]
        self.assertIs(limiter.allow("a", 10**17 + 1), True)

    def test_floor_intact_across_error_paths(self):
        # R4: the floor must never move on a raising call. Complements R1:
        # the first call here is the one that raised OverflowError
        # pre-repair; this test checks the state afterward is exactly as
        # if that call had completed cleanly.
        limiter = Limiter(1, 10**400)
        self.assertIs(limiter.allow("a", 1.5), True)
        with self.assertRaises(ValueError):
            limiter.allow("a", 1.0)
        # Still at capacity and floor intact: 1.5 is not a decrease.
        self.assertIs(limiter.allow("a", 1.5), False)

    def test_exact_float_boundary_note(self):
        # GAP 2: exact rational arithmetic differs from float arithmetic
        # at the boundary. The exact cutoff for now=10.0, window=0.1 is
        # 356685090487743283/36028797018963968, a hair BELOW the binary
        # value of float 9.9, so the event at 9.9 is still inside the
        # window and now=10.0 is denied (pure float arithmetic would
        # return True because 10.0 - 0.1 == 9.9 exactly in floats).
        limiter = Limiter(1, 0.1)
        self.assertIs(limiter.allow("a", 9.9), True)
        self.assertIs(limiter.allow("a", 10.0), False)

        # Agreeing case: the exact cutoff 0.2 - 0.1 is EXACTLY the binary
        # value of float 0.1, so the event at 0.1 is expired at now=0.2
        # (float arithmetic agrees here).
        limiter = Limiter(1, 0.1)
        self.assertIs(limiter.allow("a", 0.1), True)
        self.assertIs(limiter.allow("a", 0.2), True)

    def test_mixed_int_float_unchanged(self):
        # R5: exact arithmetic must not change small-value behavior.
        limiter = Limiter(2, 10)
        self.assertIs(limiter.allow("a", 0), True)
        self.assertIs(limiter.allow("a", 1), True)
        self.assertIs(limiter.allow("a", 10), True)
        self.assertIs(limiter.allow("a", 10), False)


class FloorInvariantTests(unittest.TestCase):
    def test_floor_equals_last_valid_seen_after_every_error(self):
        # GAP 1: pins the floor-mutation half of the repaired defect as an
        # observable post-state invariant: after ANY ValueError from
        # allow() (decrease, invalid now, bad key), the floor must still
        # equal the last valid call's timestamp — a greater-or-equal
        # timestamp must be accepted/denied per capacity, a lower one must
        # raise — and the floor must also advance on denied calls.
        limiter = Limiter(1, 10)
        self.assertIs(limiter.allow("a", 5), True)
        for bad_key, bad_now in [("a", 3), ("a", float("nan")), ("", 5)]:
            with self.subTest(key=bad_key, now=bad_now):
                with self.assertRaises(ValueError):
                    limiter.allow(bad_key, bad_now)
        with self.assertRaises(ValueError):
            limiter.allow("a", 4)  # floor still 5
        self.assertIs(limiter.allow("a", 5), False)  # at capacity; equal ok
        self.assertIs(limiter.allow("a", 6), False)  # denied; floor -> 6
        with self.assertRaises(ValueError):
            limiter.allow("a", 5)  # decrease after denial: floor is 6
        self.assertIs(limiter.allow("a", 15), True)  # event@5 expired


class ThreadSafetyTests(unittest.TestCase):
    def test_race_same_key_exact_count(self):
        # C21: 50 threads, barrier-synchronized, same key and now.
        limiter = Limiter(3, 10)
        n = 50
        barrier = threading.Barrier(n)
        results = []
        errors = []

        def worker():
            try:
                barrier.wait()
                results.append(limiter.allow("k", 0))
            except Exception as exc:  # noqa: BLE001 - recorded as failure
                errors.append(exc)

        threads = [threading.Thread(target=worker) for _ in range(n)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        self.assertEqual(errors, [])
        self.assertEqual(results.count(True), 3)
        self.assertEqual(results.count(False), n - 3)
        self.assertIs(limiter.allow("k", 0), False)
        self.assertIs(limiter.allow("k", 10), True)

    def test_race_across_keys(self):
        # C22: 8 keys x 6 threads, all synchronized on one barrier.
        limiter = Limiter(2, 10)
        keys = [f"k{i}" for i in range(8)]
        per_key = 6
        n = len(keys) * per_key
        barrier = threading.Barrier(n)
        results = []
        errors = []

        def worker(key):
            try:
                barrier.wait()
                results.append((key, limiter.allow(key, 0)))
            except Exception as exc:  # noqa: BLE001 - recorded as failure
                errors.append(exc)

        threads = [
            threading.Thread(target=worker, args=(keys[i % len(keys)],))
            for i in range(n)
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        self.assertEqual(errors, [])  # no ValueError/anything from races
        for key in keys:
            got = [ok for k, ok in results if k == key]
            self.assertEqual(len(got), per_key, key)
            self.assertEqual(sum(got), 2, key)

    def test_usable_after_rejected_calls(self):
        # C23: ValueError paths never wedge the lock.
        limiter = Limiter(2, 10)
        self.assertIs(limiter.allow("a", 5), True)
        for bad_key, bad_now in [("", 5), (2, 5), ("a", float("nan")), ("a", 3)]:
            with self.subTest(key=bad_key, now=bad_now):
                with self.assertRaises(ValueError):
                    limiter.allow(bad_key, bad_now)
        self.assertIs(limiter.allow("a", 5), True)
        self.assertIs(limiter.allow("a", 6), False)  # at capacity {5, 5}
        self.assertIs(limiter.allow("a", 15), True)  # both 5s expired (5 <= 5)


if __name__ == "__main__":
    unittest.main()
