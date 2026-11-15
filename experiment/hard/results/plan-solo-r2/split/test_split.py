"""Tests for weighted bill splitting in billing.split and billing.report."""

import unittest
from decimal import Decimal
from fractions import Fraction

from billing.report import shares_report
from billing.split import split, split_evenly


class SplitEvenlyRegression(unittest.TestCase):
    """Reports customers already received must not change."""

    def test_split_evenly_unchanged(self):
        self.assertEqual(split_evenly(100, 3), [34, 33, 33])
        self.assertEqual(split_evenly(100, 2), [50, 50])
        self.assertEqual(split_evenly(101, 4), [26, 25, 25, 25])
        self.assertEqual(split_evenly(0, 3), [0, 0, 0])
        self.assertEqual(split_evenly(-5, 3), [-1, -2, -2])

    def test_report_without_weights_unchanged(self):
        self.assertEqual(
            shares_report(100, ["ann", "bo", "cy"]),
            "ann: 0.34\nbo: 0.33\ncy: 0.33")
        self.assertEqual(shares_report(1, ["ann"]), "ann: 0.01")
        self.assertEqual(shares_report(-1, ["ann", "bo"]), "ann: 0.00\nbo: -0.01")


class SplitBasics(unittest.TestCase):
    def test_public_weighted_split(self):
        self.assertEqual(split(100, [1, 1, 2]), [25, 25, 50])

    def test_proportional_split(self):
        self.assertEqual(split(1000, [1, 2, 3, 4]), [100, 200, 300, 400])
        self.assertEqual(split(999, [1, 2, 3, 4]), [100, 200, 300, 399])

    def test_parts_sum_to_total(self):
        for total in (0, 1, 2, 7, 100, 1001, -1, -100, -777):
            for weights in ([1], [1, 1], [1, 1, 2], [3, 5, 7, 11], [10, 1]):
                self.assertEqual(sum(split(total, weights)), total)

    def test_within_one_cent_of_exact_share(self):
        for total in (100, 12345, -12345):
            for weights in ([1, 2, 3], [1, 1, 1, 7], [2, 3, 5, 8]):
                weights_fraction = [Fraction(w) for w in weights]
                total_weight = sum(weights_fraction)
                parts = split(total, weights)
                for part, weight in zip(parts, weights_fraction):
                    exact = Fraction(total) * weight / total_weight
                    distance = part - exact
                    self.assertTrue(-1 < distance < 1,
                                    (total, weights, part, exact))

    def test_zero_weight_pays_nothing(self):
        self.assertEqual(split(100, [0, 1, 1]), [0, 50, 50])
        self.assertEqual(split(101, [0, 1, 1]), [0, 51, 50])
        self.assertEqual(split(100, [1, 0]), [100, 0])
        self.assertEqual(split(-100, [0, 1]), [0, -100])

    def test_single_payer(self):
        self.assertEqual(split(12345, [42]), [12345])
        self.assertEqual(split(-12345, [Fraction(1, 3)]), [-12345])

    def test_equal_weights_match_split_evenly(self):
        for total in (0, 1, 2, 3, 5, 100, 1001, -1, -5, -1001):
            for count in (1, 2, 3, 5, 8):
                weights = [7] * count
                self.assertEqual(split(total, weights),
                                 split_evenly(total, count),
                                 (total, count))

    def test_equal_float_weights_match_split_evenly(self):
        for total in (100, -5, 1001):
            for count in (2, 3, 4):
                weights = [0.5] * count
                self.assertEqual(split(total, weights),
                                 split_evenly(total, count),
                                 (total, count))

    def test_deterministic(self):
        weights = [1, 2, Decimal("0.3"), Fraction(5, 7), 0]
        self.assertEqual(split(999, weights), split(999, weights))
        self.assertEqual(split(-999, weights), split(-999, weights))

    def test_accepts_list_and_tuple(self):
        self.assertEqual(split(100, (1, 1, 2)), [25, 25, 50])

    def test_accepts_decimal_and_fraction_weights(self):
        self.assertEqual(split(100, [Decimal("0.5"), Decimal("0.5")]), [50, 50])
        self.assertEqual(
            split(100, [Fraction(1, 3), Fraction(2, 3)]), [33, 67])
        self.assertEqual(split(100, [1.0, 1.0]), [50, 50])
        self.assertEqual(split(100, [1, 1.0]), [50, 50])


class SplitErrors(unittest.TestCase):
    def test_total_must_be_an_integer(self):
        for bad_total in (1.0, "100", None, True, False, Decimal(100)):
            with self.assertRaises(ValueError, msg=bad_total):
                split(bad_total, [1, 1])

    def test_weights_container(self):
        with self.assertRaises(ValueError):
            split(100, [])
        with self.assertRaises(ValueError):
            split(100, "12")
        with self.assertRaises(ValueError):
            split(100, 5)
        with self.assertRaises(ValueError):
            split(100, None)

    def test_bad_weights(self):
        for bad_weight in (-1, -0.5, Decimal("-0.1"), Fraction(-1, 3),
                           float("inf"), float("-inf"), float("nan"),
                           Decimal("Infinity"), Decimal("-Infinity"),
                           Decimal("NaN"), "1", None, True, False, [1]):
            with self.assertRaises(ValueError, msg=bad_weight):
                split(100, [bad_weight])

    def test_all_zero_weights(self):
        for zeros in ([0], [0, 0], [0.0, 0, Decimal(0)]):
            with self.assertRaises(ValueError):
                split(100, zeros)


class ReportWeights(unittest.TestCase):
    def test_report_with_weights(self):
        self.assertEqual(
            shares_report(100, ["ann", "bo", "cy"], [1, 1, 2]),
            "ann: 0.25\nbo: 0.25\ncy: 0.50")

    def test_report_with_tuple_weights(self):
        self.assertEqual(
            shares_report(100, ["ann", "bo"], (3, 1)),
            "ann: 0.75\nbo: 0.25")

    def test_report_weight_count_must_match_names(self):
        with self.assertRaises(ValueError):
            shares_report(100, ["ann", "bo"], [1])
        with self.assertRaises(ValueError):
            shares_report(100, ["ann", "bo"], [1, 2, 3])
        with self.assertRaises(ValueError):
            shares_report(100, ["ann", "bo"], 5)

    def test_report_propagates_split_errors(self):
        with self.assertRaises(ValueError):
            shares_report(100, ["ann"], [0])
        with self.assertRaises(ValueError):
            shares_report(100.5, ["ann"], [1])
        with self.assertRaises(ValueError):
            shares_report(100, ["ann"], [-1])

    def test_report_without_weights_ignores_the_parameter(self):
        self.assertEqual(
            shares_report(100, ["ann", "bo"], None),
            shares_report(100, ["ann", "bo"]))


if __name__ == "__main__":
    unittest.main()
