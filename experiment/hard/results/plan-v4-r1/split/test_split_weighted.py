import math
import unittest
from decimal import Decimal
from fractions import Fraction

from billing.money import format_cents
from billing.report import shares_report
from billing.split import split, split_evenly


def exact_share(total_cents, weights):
    """The exact proportional share of each payer, as a Fraction."""
    exact = [Fraction(w) for w in weights]
    total_weight = sum(exact)
    return [total_cents * w / total_weight for w in exact]


class SplitProperties(unittest.TestCase):
    WEIGHT_SETS = [
        [1, 1, 2],
        [1],
        [1, 1, 1, 1],
        [0, 3, 5],
        [7, 0, 0],
        [0.5, 1.5],
        [0.1, 0.2, 0.3],
        [Decimal("0.25"), Decimal("0.75")],
        [Fraction(1, 3), Fraction(2, 3)],
        [Fraction(1, 7), Fraction(3, 7), Fraction(3, 7)],
        [2, 3, 5, 7, 11],
        [1000000, 1],
        [1, 1, 1, 1, 1, 1, 1, 1, 1, 2],
    ]

    def check_properties(self, total, weights):
        parts = split(total, weights)
        self.assertEqual(len(parts), len(weights))
        self.assertEqual(sum(parts), total)
        for part, share, weight in zip(parts, exact_share(total, weights), weights):
            self.assertLess(abs(Fraction(part) - share), 1)
            if weight == 0:
                self.assertEqual(part, 0)

    def test_sum_exact_and_max_error(self):
        totals = list(range(-500, 501)) + [-1000000, 999999, 123456789, -987654321]
        for total in totals:
            for weights in self.WEIGHT_SETS:
                self.check_properties(total, weights)

    def test_deterministic(self):
        for total in (-77, 0, 1, 100, 12345):
            for weights in self.WEIGHT_SETS:
                self.assertEqual(split(total, weights), split(total, weights))

    def test_equal_weights_match_split_evenly(self):
        for total in range(-300, 301):
            for count in (1, 2, 3, 4, 7, 10):
                self.assertEqual(split(total, [1] * count), split_evenly(total, count))
                self.assertEqual(split(total, [2.5] * count), split_evenly(total, count))

    def test_documented_example(self):
        self.assertEqual(split(100, [1, 1, 2]), [25, 25, 50])


class SplitValueErrors(unittest.TestCase):
    def assertValueError(self, total, weights):
        with self.assertRaises(ValueError):
            split(total, weights)

    def test_non_integer_total(self):
        for total in (1.0, "100", Decimal(100), Fraction(100, 1), None):
            self.assertValueError(total, [1, 1])

    def test_bool_total(self):
        self.assertValueError(True, [1, 1])
        self.assertValueError(False, [1, 1])

    def test_no_weights(self):
        self.assertValueError(100, [])
        self.assertValueError(100, ())

    def test_weights_not_list_or_tuple(self):
        self.assertValueError(100, "11")
        self.assertValueError(100, {1: 1, 2: 1})
        self.assertValueError(100, None)
        self.assertValueError(100, 3)

    def test_negative_weight(self):
        self.assertValueError(100, [1, -1])
        self.assertValueError(100, [-0.5, 0.5])
        self.assertValueError(100, [Decimal("-0.1"), 1])
        self.assertValueError(100, [Fraction(-1, 2), 1])

    def test_non_finite_weight(self):
        self.assertValueError(100, [1, float("nan")])
        self.assertValueError(100, [1, float("inf")])
        self.assertValueError(100, [1, float("-inf")])
        self.assertValueError(100, [Decimal("NaN"), 1])
        self.assertValueError(100, [Decimal("Infinity"), 1])

    def test_non_numeric_weight(self):
        self.assertValueError(100, [1, "1"])
        self.assertValueError(100, [1, None])
        self.assertValueError(100, [True, 1])

    def test_all_zero_weights(self):
        self.assertValueError(100, [0, 0, 0])
        self.assertValueError(100, [0.0, Decimal(0), Fraction(0)])


class ZeroWeightPayers(unittest.TestCase):
    def test_zero_weight_pays_nothing(self):
        self.assertEqual(split(100, [0, 1, 1]), [0, 50, 50])
        self.assertEqual(split(100, [3, 0, 1]), [75, 0, 25])
        self.assertEqual(split(-9, [1, 0]), [-9, 0])
        # Every last cent goes to payers with weight.
        self.assertEqual(split(7, [0, 0, 3, 4]), [0, 0, 3, 4])

    def test_only_zero_weights_rejected(self):
        with self.assertRaises(ValueError):
            split(7, [0, 0])


class FloatAndDecimalWeights(unittest.TestCase):
    def test_float_weights_treated_exactly(self):
        # 0.1 as a float is 3602879701896397/36028797018963968, slightly
        # below 1/10; three equal such weights still split like split_evenly.
        parts = split(100, [0.1, 0.1, 0.1])
        self.assertEqual(parts, split_evenly(100, 3))
        self.assertEqual(sum(parts), 100)

    def test_decimal_weights(self):
        self.assertEqual(split(4, [Decimal("0.1"), Decimal("0.9")]), [0, 4])
        self.assertEqual(split(10, [Decimal("0.5"), Decimal("0.5")]), [5, 5])


class SharesReportTests(unittest.TestCase):
    def test_without_weights_unchanged(self):
        self.assertEqual(
            shares_report(100, ["ann", "bo", "cy"]),
            "ann: 0.34\nbo: 0.33\ncy: 0.33",
        )
        for total in range(-50, 51):
            names = ["a", "b", "c", "d"]
            self.assertEqual(shares_report(total, names), shares_report(total, names, None))
            self.assertEqual(
                shares_report(total, names),
                "\n".join(
                    "%s: %s" % (n, format_cents(p))
                    for n, p in zip(names, split_evenly(total, len(names)))
                ),
            )

    def test_with_weights(self):
        self.assertEqual(
            shares_report(100, ["ann", "bo", "cy"], [1, 1, 2]),
            "ann: 0.25\nbo: 0.25\ncy: 0.50",
        )
        self.assertEqual(
            shares_report(100, ["ann", "bo"], [0, 2]),
            "ann: 0.00\nbo: 1.00",
        )
        # Exact shares -7.5 and -2.5; both floor to one cent below, and the
        # leftover cent goes to the earlier payer (largest remainder, tie).
        self.assertEqual(
            shares_report(-10, ["ann", "bo"], [3, 1]),
            "ann: -0.07\nbo: -0.03",
        )

    def test_weights_tuple_accepted(self):
        self.assertEqual(shares_report(100, ["a", "b"], (1, 3)), "a: 0.25\nb: 0.75")

    def test_wrong_number_of_weights(self):
        with self.assertRaises(ValueError):
            shares_report(100, ["ann", "bo", "cy"], [1, 1])
        with self.assertRaises(ValueError):
            shares_report(100, ["ann", "bo"], [1, 1, 1])
        with self.assertRaises(ValueError):
            shares_report(100, ["ann"], [])


if __name__ == "__main__":
    unittest.main()
