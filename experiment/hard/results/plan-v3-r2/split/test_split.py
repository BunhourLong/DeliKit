import random
import unittest
from decimal import Decimal
from fractions import Fraction

from billing.report import shares_report
from billing.split import split, split_evenly


class SplitEqualWeightsTests(unittest.TestCase):
    """Equal weights must reproduce split_evenly exactly, both signs."""

    def test_positive(self):
        self.assertEqual(split(100, [1, 1, 1]), [34, 33, 33])
        self.assertEqual(split(7, [1, 1, 1]), [3, 2, 2])
        self.assertEqual(split(100, [1] * 6), [17, 17, 17, 17, 16, 16])
        self.assertEqual(split(100, [1] * 7), [15, 15, 14, 14, 14, 14, 14])
        self.assertEqual(split(101, [1] * 6), [17, 17, 17, 17, 17, 16])

    def test_negative(self):
        self.assertEqual(split(-1, [1, 1, 1]), [0, 0, -1])
        self.assertEqual(split(-5, [1, 1]), [-2, -3])
        self.assertEqual(split(-100, [1, 1, 1]), [-33, -33, -34])
        self.assertEqual(split(-1, [1, 1]), [0, -1])
        self.assertEqual(split(-2, [1, 1, 1]), [0, -1, -1])
        self.assertEqual(split(-4, [1, 1, 1]), [-1, -1, -2])
        self.assertEqual(split(-100, [1] * 6), [-16, -16, -17, -17, -17, -17])

    def test_equal_weights_of_any_numeric_type(self):
        self.assertEqual(split(100, [1.0, 1.0, 1.0]), [34, 33, 33])
        self.assertEqual(split(100, [Decimal(1)] * 3), [34, 33, 33])
        self.assertEqual(split(100, [Fraction(1)] * 3), [34, 33, 33])
        self.assertEqual(split(-5, [Decimal(1), Decimal(1)]), [-2, -3])
        self.assertEqual(split(100, [Fraction(1, 3)] * 3), [34, 33, 33])

    def test_matches_split_evenly_property(self):
        totals = list(range(-1000, 1001, 37)) + [10 ** 20 + 1, -(10 ** 20 + 1)]
        for total in totals:
            for count in range(1, 9):
                with self.subTest(total=total, count=count):
                    self.assertEqual(split(total, [1] * count), split_evenly(total, count))


class SplitUnequalTests(unittest.TestCase):
    def test_basic_weights(self):
        self.assertEqual(split(100, [1, 1, 2]), [25, 25, 50])
        self.assertEqual(split(100, [1, 2]), [33, 67])
        self.assertEqual(split(100, [0, 1, 3]), [0, 25, 75])
        self.assertEqual(split(100, [0, 1, 1]), [0, 50, 50])
        self.assertEqual(split(5, [1, 2]), [2, 3])
        self.assertEqual(split(-100, [1, 2, 3]), [-17, -33, -50])

    def test_order_never_changes(self):
        self.assertEqual(split(1, [3, 2, 1]), [1, 0, 0])
        self.assertEqual(split(1, [1, 2, 3]), [0, 0, 1])
        self.assertEqual(split(-1, [1000, 1, 1]), [-1, 0, 0])

    def test_zero_weight_payer_never_gets_a_cent(self):
        self.assertEqual(split(1, [0, 1, 1]), [0, 1, 0])
        self.assertEqual(split(-5, [0, 1, 1]), [0, -2, -3])
        self.assertEqual(split(0, [0, 1, 2]), [0, 0, 0])

    def test_single_payer(self):
        self.assertEqual(split(123, [5]), [123])
        self.assertEqual(split(0, [1]), [0])

    def test_tuple_accepted_list_returned(self):
        self.assertEqual(split(100, (1, 1, 2)), [25, 25, 50])
        self.assertIsInstance(split(100, (1, 1, 2)), list)


class SplitMixedTypeTests(unittest.TestCase):
    def test_mixed_numeric_types(self):
        self.assertEqual(
            split(100, [1, 0.5, Decimal("0.5"), Fraction(1, 2)]), [40, 20, 20, 20]
        )

    def test_float_weights(self):
        self.assertEqual(split(100, [0.1, 0.2, 0.7]), [10, 20, 70])
        self.assertEqual(split(3, [0.1, 0.2, 0.7]), [0, 1, 2])
        self.assertEqual(split(100, [0.1] * 10), [10] * 10)

    def test_big_totals_stay_exact(self):
        self.assertEqual(
            split(10 ** 20 + 1, [1, 1, 1]),
            [33333333333333333334, 33333333333333333334, 33333333333333333333],
        )

    def test_huge_weight_no_float_overflow(self):
        self.assertEqual(split(100, [Fraction(10 ** 400), 1]), [100, 0])


class SplitPropertiesTests(unittest.TestCase):
    def _random_cases(self):
        rng = random.Random(20261113)
        weight_pool = [
            0, 1, 2, 3, 7,
            0.5, 1.5, 0.1, 2.0,
            Decimal("0.25"), Decimal("3"),
            Fraction(1, 2), Fraction(4, 3),
            1 / 3, 10 ** 50,
        ]
        totals = [0, 1, -1, 7, -7, 100, -100, 1000, -1000,
                  10 ** 20 + 1, -(10 ** 20 + 1), 1234567890123, -987654321]
        cases = []
        for _ in range(60):
            n = rng.randint(1, 6)
            weights = [rng.choice(weight_pool) for _ in range(n)]
            if all(Fraction(w) == 0 for w in weights):
                weights[rng.randrange(n)] = 1
            cases.append((rng.choice(totals), weights))
        return cases

    def test_sum_exact_and_within_one_cent(self):
        for total, weights in self._random_cases():
            with self.subTest(total=total, weights=weights):
                parts = split(total, weights)
                self.assertEqual(sum(parts), total)
                exact_weights = [Fraction(w) for w in weights]
                denom = sum(exact_weights, Fraction(0))
                for part, weight in zip(parts, exact_weights):
                    self.assertLess(
                        abs(Fraction(total) * weight / denom - part), 1
                    )
                    if weight == 0:
                        self.assertEqual(part, 0)

    def test_deterministic(self):
        for total, weights in self._random_cases():
            with self.subTest(total=total, weights=weights):
                self.assertEqual(split(total, weights), split(total, weights))


class SplitValidationTests(unittest.TestCase):
    def _assert_value_error(self, *args):
        with self.assertRaises(ValueError):
            split(*args)

    def test_bad_totals(self):
        for total in (True, False, 100.0, Decimal("100"), Fraction(100), "100"):
            with self.subTest(total=total):
                self._assert_value_error(total, [1])

    def test_bad_weights_container(self):
        for weights in (None, "12", {"w": 1}, (w for w in [1, 2]), 42):
            with self.subTest(weights=weights):
                self._assert_value_error(100, weights)

    def test_empty_weights(self):
        self._assert_value_error(100, [])
        self._assert_value_error(0, ())

    def test_bad_weight_values(self):
        bad = ["1", "2", None, {"w": 1}, True, -1, Fraction(-1, 2),
               float("nan"), float("inf"), float("-inf"),
               Decimal("NaN"), Decimal("sNaN"), Decimal("Infinity")]
        for weight in bad:
            with self.subTest(weight=weight):
                self._assert_value_error(100, [weight])

    def test_all_zero_weights(self):
        for weights in ([0, 0, 0], [0], (0,)):
            with self.subTest(weights=weights):
                self._assert_value_error(100, weights)
        self._assert_value_error(0, [0])
        self._assert_value_error(123, [0])


class SharesReportTests(unittest.TestCase):
    def test_no_weights_unchanged(self):
        self.assertEqual(
            shares_report(100, ["ann", "bo", "cy"]),
            "ann: 0.34\nbo: 0.33\ncy: 0.33",
        )
        self.assertEqual(shares_report(-5, ["a", "b"]), "a: -0.02\nb: -0.03")

    def test_with_weights(self):
        self.assertEqual(
            shares_report(100, ["ann", "bo", "cy"], [1, 1, 1]),
            "ann: 0.34\nbo: 0.33\ncy: 0.33",
        )
        self.assertEqual(
            shares_report(100, ["ann", "bo", "cy"], [1, 2, 1]),
            "ann: 0.25\nbo: 0.50\ncy: 0.25",
        )

    def test_weight_count_mismatch(self):
        with self.assertRaises(ValueError):
            shares_report(100, ["a", "b"], [1, 1, 1])
        with self.assertRaises(ValueError):
            shares_report(100, ["a", "b", "c"], [1, 1])

    def test_all_zero_weights_propagate(self):
        with self.assertRaises(ValueError):
            shares_report(100, ["a"], [0])

    def test_empty_names_and_weights(self):
        with self.assertRaises(ValueError):
            shares_report(100, [], [])


class SplitCoveragePinsTests(unittest.TestCase):
    """Coverage pins confirmed by the independent review of split()."""

    def test_float_weights_use_exact_binary_value(self):
        # Fraction(str(w)) would give exact 1/10 and pin [10^16, 2*10^16, 7*10^16]
        # instead; these values distinguish the exact float conversion.
        self.assertEqual(
            split(10 ** 17, [0.1, 0.2, 0.7]),
            [10000000000000001, 20000000000000002, 69999999999999997],
        )

    def test_decimal_exponent_and_signed_zero_forms(self):
        self.assertEqual(split(1000, [Decimal("1E+3")]), [1000])
        self.assertEqual(split(100, [Decimal("-0.0"), Decimal(1)]), [0, 100])
        self.assertEqual(split(100, [Decimal("-0"), Decimal(1)]), [0, 100])
        self.assertEqual(split(100, [Decimal("0.10")]), [100])

    def test_returns_fresh_list_without_mutating_weights(self):
        weights = [1, 2]
        result = split(100, weights)
        self.assertIsInstance(result, list)
        self.assertIsNot(result, weights)
        self.assertEqual(weights, [1, 2])
        result[0] += 5
        self.assertEqual(weights, [1, 2])
        self.assertEqual(split(100, [1, 2]), [33, 67])

    def test_parts_are_exactly_int(self):
        for weights in ([1, 2], [0.5, 0.5]):
            for part in split(100, weights):
                self.assertIs(type(part), int)

    def test_tuple_of_decimals_accepted(self):
        self.assertEqual(split(100, (Decimal("0.25"), Decimal("0.75"))), [25, 75])

    def test_negative_large_total_unequal_weights(self):
        # Independent exact computation: share_i = Fraction(total) * w / S,
        # floored, leftover cents to the largest fractional remainders with
        # ties broken by the smaller index.
        total = -(10 ** 20 + 3)
        shares = [
            Fraction(total) * Fraction(w) / Fraction(6) for w in (1, 2, 3)
        ]
        parts = [share.numerator // share.denominator for share in shares]
        leftover = total - sum(parts)
        order = sorted(range(len(parts)), key=lambda i: (parts[i] - shares[i], i))
        for i in order[:leftover]:
            parts[i] += 1
        self.assertEqual(
            split(total, [1, 2, 3]),
            [-16666666666666666667, -33333333333333333334, -50000000000000000002],
        )
        self.assertEqual(sum(split(total, [1, 2, 3])), total)

    def test_report_does_not_mutate_names_or_weights(self):
        names = ["a", "b"]
        weights = [1, 1]
        report = shares_report(100, names, weights)
        self.assertIsInstance(report, str)
        self.assertEqual(names, ["a", "b"])
        self.assertEqual(weights, [1, 1])


class SharesReportErrorOrderTests(unittest.TestCase):
    def test_length_error_wins_over_all_zero_weights(self):
        # The length check in shares_report runs before split(), so a length
        # mismatch must not surface as the all-zero-weights error.
        with self.assertRaises(ValueError):
            shares_report(100, ["a", "b"], [0, 0, 0])


if __name__ == "__main__":
    unittest.main()
