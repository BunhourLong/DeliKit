import unittest
from decimal import Decimal
from fractions import Fraction

from billing.report import shares_report
from billing.split import split, split_evenly


def exact_share(total, weights, index):
    total_weight = sum(Fraction(w) for w in weights)
    return Fraction(total) * Fraction(weights[index]) / total_weight


class SplitSumTests(unittest.TestCase):
    def test_public_example(self):
        self.assertEqual(split(100, [1, 1, 2]), [25, 25, 50])

    def test_parts_sum_to_total(self):
        totals = [0, 1, 2, 3, 7, 100, 999, 1000, 12345, -1, -7, -100, -999, -12345]
        weight_sets = [
            [1],
            [1, 1],
            [1, 1, 1],
            [1, 1, 2],
            [3, 5, 7],
            [1, 0, 3],
            [0, 1],
            [7, 0, 0, 3],
            [1.5, 2.5],
            [Decimal("0.1"), Decimal("0.3")],
            [Fraction(1, 3), Fraction(2, 3)],
            [2, Fraction(1, 2), Decimal("1.25"), 3],
        ]
        for total in totals:
            for weights in weight_sets:
                parts = split(total, weights)
                self.assertEqual(len(parts), len(weights))
                self.assertEqual(sum(parts), total, (total, weights))

    def test_weight_zero_payers_pay_nothing(self):
        for total in [100, -100, 0, 7, -7, 1, -1]:
            self.assertEqual(split(total, [0, 5]), [0, total])
            parts = split(total, [5, 0, 3])
            self.assertEqual(parts[1], 0)
            self.assertEqual(sum(parts), total)
        # Zero-weight payer in the middle of ties: 1 cent between [0, 1, 1]
        # goes to the first positive-weight payer, index 1.
        self.assertEqual(split(1, [0, 1, 1]), [0, 1, 0])

    def test_equal_weights_match_split_evenly(self):
        for count in range(1, 8):
            for total in [0, 1, 2, 3, 5, 100, 101, 997, -1, -2, -5, -100, -997, -7, 7]:
                weights = [2] * count  # any equal weights, not just 1
                self.assertEqual(split(total, weights), split_evenly(total, count), (total, count))

    def test_deviation_below_one_cent(self):
        cases = [
            (100, [1, 1, 2]),
            (10, [1, 1, 1]),
            (-7, [3, 5, 7]),
            (999, [1, 0, 3]),
            (12345, [7, 1, 1, 1]),
            (-12345, [1.5, 2.5, 4.0]),
            (1, [1, 1, 1, 1, 1]),
            (3, [Decimal("0.1"), Fraction(1, 3)]),
        ]
        for total, weights in cases:
            parts = split(total, weights)
            for index, part in enumerate(parts):
                share = exact_share(total, weights, index)
                self.assertLess(abs(part - share), 1, (total, weights, index))

    def test_float_decimal_fraction_weights(self):
        self.assertEqual(split(100, [1.0, 1.0, 2.0]), [25, 25, 50])
        self.assertEqual(split(100, (1, 1, 2)), [25, 25, 50])
        self.assertEqual(
            split(100, [Decimal("0.25"), Decimal("0.25"), Decimal("0.5")]), [25, 25, 50]
        )
        self.assertEqual(
            split(100, [Fraction(1, 4), Fraction(1, 4), Fraction(1, 2)]), [25, 25, 50]
        )
        # Float 0.1 is converted exactly (its binary value), shares still sum right.
        parts = split(1000, [0.1, 0.2, 0.7])
        self.assertEqual(sum(parts), 1000)
        self.assertEqual(parts, split(1000, [Fraction(0.1), Fraction(0.2), Fraction(0.7)]))

    def test_single_payer_gets_everything(self):
        self.assertEqual(split(123, [5]), [123])
        self.assertEqual(split(-123, [5]), [-123])

    def test_determinism(self):
        for total, weights in [(100, [1, 1, 2]), (-99, [1.5, 2, Fraction(3, 4)])]:
            self.assertEqual(split(total, weights), split(total, weights))

    def test_ties_break_by_index(self):
        # 101 split 4 equal ways: the first payers take the odd cents.
        self.assertEqual(split(101, [1, 1, 1, 1]), [26, 25, 25, 25])
        self.assertEqual(split(103, [1, 1, 1, 1]), [26, 26, 26, 25])
        self.assertEqual(split(-101, [1, 1, 1, 1]), [-25, -25, -25, -26])
        self.assertEqual(split(-103, [1, 1, 1, 1]), [-25, -26, -26, -26])


class SplitValueErrorTests(unittest.TestCase):
    def assertValueError(self, callable, *args):
        with self.assertRaises(ValueError):
            callable(*args)

    def test_non_integer_totals(self):
        for bad in [1.0, 100.5, Decimal(100), "100", None, 100.0 + 0j]:
            self.assertValueError(split, bad, [1])

    def test_bool_total_rejected(self):
        self.assertValueError(split, True, [1])
        self.assertValueError(split, False, [1])

    def test_no_weights(self):
        self.assertValueError(split, 100, [])
        self.assertValueError(split, 100, ())

    def test_weights_must_be_list_or_tuple(self):
        for bad in ["11", {"a": 1}, 5, None, {1, 2}]:
            self.assertValueError(split, 100, bad)

    def test_negative_weights(self):
        for bad in [-1, -0.5, Decimal("-1"), Fraction(-1, 3)]:
            self.assertValueError(split, 100, [1, bad])
            self.assertValueError(split, 100, [bad, 1])

    def test_non_finite_float_weights(self):
        for bad in [float("nan"), float("inf"), float("-inf")]:
            self.assertValueError(split, 100, [1, bad])

    def test_non_finite_decimal_weights(self):
        for bad in [Decimal("nan"), Decimal("Infinity"), Decimal("-Infinity")]:
            self.assertValueError(split, 100, [1, bad])

    def test_bool_weights_rejected(self):
        # Documented choice: a bool is not a sensible weight, even though it
        # is an int subclass, so split rejects it with ValueError.
        self.assertValueError(split, 100, [True])
        self.assertValueError(split, 100, [1, False])

    def test_unsupported_weight_types(self):
        for bad in ["1", complex(1, 0), None, [1]]:
            self.assertValueError(split, 100, [1, bad])

    def test_all_zero_weights(self):
        self.assertValueError(split, 100, [0])
        self.assertValueError(split, 100, [0, 0, 0])
        self.assertValueError(split, 100, [0.0, Decimal(0), Fraction(0)])


class SharesReportTests(unittest.TestCase):
    def test_no_weights_output_unchanged(self):
        self.assertEqual(
            shares_report(100, ["ann", "bo", "cy"]), "ann: 0.34\nbo: 0.33\ncy: 0.33"
        )

    def test_with_weights(self):
        self.assertEqual(
            shares_report(100, ["ann", "bo", "cy"], [1, 1, 2]),
            "ann: 0.25\nbo: 0.25\ncy: 0.50",
        )

    def test_with_weights_negative_total(self):
        self.assertEqual(
            shares_report(-100, ["ann", "bo", "cy"], [1, 1, 2]),
            "ann: -0.25\nbo: -0.25\ncy: -0.50",
        )

    def test_with_float_weights(self):
        self.assertEqual(
            shares_report(100, ["ann", "bo"], [0.5, 0.5]), "ann: 0.50\nbo: 0.50"
        )

    def test_weight_count_mismatch(self):
        with self.assertRaises(ValueError):
            shares_report(100, ["ann", "bo"], [1, 1, 2])
        with self.assertRaises(ValueError):
            shares_report(100, ["ann", "bo", "cy"], [1, 1])
        with self.assertRaises(ValueError):
            shares_report(100, ["ann"], [])

    def test_with_weights_propagates_split_errors(self):
        with self.assertRaises(ValueError):
            shares_report(100, ["ann", "bo"], [0, 0])
        with self.assertRaises(ValueError):
            shares_report(100, ["ann", "bo"], [1, -1])


if __name__ == "__main__":
    unittest.main()
