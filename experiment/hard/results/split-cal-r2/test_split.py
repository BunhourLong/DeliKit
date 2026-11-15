import unittest
from decimal import Decimal
from fractions import Fraction

from billing.report import shares_report
from billing.split import split, split_evenly


class SplitValidationTests(unittest.TestCase):
    def test_non_integer_total_raises(self):
        for bad in (1.0, "100", None, Decimal(100), Fraction(100), True):
            with self.assertRaises(ValueError):
                split(bad, [1, 1])

    def test_no_weights_raises(self):
        for bad in ([], ()):
            with self.assertRaises(ValueError):
                split(100, bad)
        with self.assertRaises(ValueError):
            split(100, "ab")

    def test_negative_weight_raises(self):
        for bad in (-1, -0.5, Decimal("-0.5"), Fraction(-1, 3)):
            with self.assertRaises(ValueError):
                split(100, [1, bad])

    def test_non_finite_weight_raises(self):
        for bad in (float("inf"), float("-inf"), float("nan"),
                    Decimal("Infinity"), Decimal("NaN")):
            with self.assertRaises(ValueError):
                split(100, [1, bad])

    def test_non_numeric_weight_raises(self):
        for bad in ("1", None, object(), 1j):
            with self.assertRaises(ValueError):
                split(100, [1, bad])

    def test_bool_weight_raises(self):
        with self.assertRaises(ValueError):
            split(100, [True, 1])

    def test_all_zero_weights_raises(self):
        with self.assertRaises(ValueError):
            split(100, [0, 0, 0])
        with self.assertRaises(ValueError):
            split(100, [0.0, Fraction(0)])

    def test_weights_must_be_list_or_tuple(self):
        with self.assertRaises(ValueError):
            split(100, iter([1, 1]))


class SplitBehaviourTests(unittest.TestCase):
    def test_simple_integer_weights(self):
        self.assertEqual(split(100, [1, 1, 2]), [25, 25, 50])

    def test_weights_may_be_a_tuple(self):
        self.assertEqual(split(100, (1, 1, 2)), [25, 25, 50])

    def test_zero_weight_payer_pays_nothing(self):
        self.assertEqual(split(10, [1, 0, 1]), [5, 0, 5])
        self.assertEqual(split(10, [0, 1]), [0, 10])

    def test_equal_weights_match_split_evenly(self):
        for total in (-100, -7, -1, 0, 1, 7, 100, 1000):
            for count in (1, 2, 3, 7, 8):
                weights = [1] * count
                self.assertEqual(
                    split(total, weights), split_evenly(total, count),
                    "total=%r count=%r" % (total, count),
                )

    def test_float_weights_match_integer_equivalents(self):
        self.assertEqual(split(100, [0.5, 0.5]), [50, 50])
        self.assertEqual(split(100, [0.25, 0.25, 0.5]), [25, 25, 50])

    def test_decimal_and_fraction_weights(self):
        self.assertEqual(
            split(100, [Decimal("1"), Decimal("1"), Decimal("2")]),
            [25, 25, 50],
        )
        thirds = [Fraction(1, 3)] * 3
        self.assertEqual(split(100, thirds), split(100, [1, 1, 1]))
        self.assertEqual(split(100, thirds), [34, 33, 33])

    def test_negative_total(self):
        parts = split(-100, [1, 1, 2])
        self.assertEqual(parts, [-25, -25, -50])
        self.assertEqual(sum(parts), -100)
        self.assertEqual(split(-10, [1, 0, 1]), [-5, 0, -5])

    def test_zero_total(self):
        self.assertEqual(split(0, [1, 2, 3]), [0, 0, 0])

    def test_deterministic(self):
        weights = [2, 3, 5.5, Fraction(1, 3), 7]
        first = split(12345, weights)
        for _ in range(5):
            self.assertEqual(split(12345, weights), first)


class SplitPropertyTests(unittest.TestCase):
    WEIGHT_SETS = [
        [1, 1, 1], [1, 1, 2], [1, 0, 1], [3, 5, 7], [1, 2, 3, 4],
        [2, 3, 5.5], [Fraction(1, 3), Fraction(2, 3)],
        [Decimal("0.1"), Decimal("0.3"), Decimal("0.6")],
        [10, 1], [1, 10, 100], [0, 0, 5], [1, 1, 1, 1, 1, 1, 1],
    ]

    def _check_invariants(self, total, weights):
        exact_weight = sum(Fraction(w) for w in weights if w)
        parts = split(total, weights)
        self.assertEqual(len(parts), len(weights))
        self.assertEqual(sum(parts), total)
        for part, weight in zip(parts, weights):
            if weight == 0:
                self.assertEqual(part, 0)
            else:
                share = Fraction(total) * Fraction(weight) / exact_weight
                self.assertLess(abs(Fraction(part) - share), 1,
                                "total=%r weights=%r" % (total, weights))

    def test_properties_over_many_totals(self):
        for weights in self.WEIGHT_SETS:
            for total in range(-55, 56):
                self._check_invariants(total, weights)

    def test_large_values(self):
        self._check_invariants(10 ** 15 + 7, [999999, 1, 12345, 7])
        self._check_invariants(-(10 ** 15 + 7), [999999, 1, 12345, 7])


class ReportTests(unittest.TestCase):
    def test_without_weights_unchanged(self):
        self.assertEqual(
            shares_report(100, ["ann", "bo", "cy"]),
            "ann: 0.34\nbo: 0.33\ncy: 0.33",
        )

    def test_with_weights(self):
        self.assertEqual(
            shares_report(100, ["ann", "bo", "cy"], [1, 1, 2]),
            "ann: 0.25\nbo: 0.25\ncy: 0.50",
        )
        self.assertEqual(
            shares_report(100, ["ann", "cy"], [0, 1]),
            "ann: 0.00\ncy: 1.00",
        )

    def test_weight_count_must_match_names(self):
        with self.assertRaises(ValueError):
            shares_report(100, ["ann", "bo"], [1, 1, 2])
        with self.assertRaises(ValueError):
            shares_report(100, ["ann", "bo", "cy"], [1, 1])


if __name__ == "__main__":
    unittest.main()
