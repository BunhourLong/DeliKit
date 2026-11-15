"""Held-out suite for the split task. Each expectation follows from TASK.md or from
the behaviour of the existing package."""
import random
import unittest
from decimal import Decimal
from fractions import Fraction

from billing.report import shares_report
from billing.split import split, split_evenly


class HeldOut(unittest.TestCase):
    def check(self, total, weights):
        """The stated properties: integers, exact sum, less than a cent from the exact share."""
        parts = split(total, weights)
        self.assertEqual(len(parts), len(weights))
        for part in parts:
            self.assertIs(type(part), int)
        self.assertEqual(sum(parts), total)
        whole = sum(Fraction(w) for w in weights)
        for part, weight in zip(parts, weights):
            self.assertLess(abs(part - total * Fraction(weight) / whole), 1, (total, weights, parts))
        return parts

    def test_exact_proportions(self):
        self.assertEqual(self.check(100, [1, 1, 2]), [25, 25, 50])
        self.assertEqual(self.check(1000, [5, 3, 2]), [500, 300, 200])
        self.assertEqual(self.check(0, [1, 2]), [0, 0])

    def test_single_payer(self):
        self.assertEqual(self.check(-7, [5]), [-7])
        self.assertEqual(self.check(1, [0.001]), [1])

    def test_remainders(self):
        self.check(100, [1, 2])
        self.check(1, [1, 2, 3])
        self.check(101, [3, 3, 1])
        self.check(99999, [7, 11, 13, 17])

    def test_negative_totals(self):
        self.check(-100, [1, 2])
        self.check(-1, [1, 2, 3])
        self.check(-99999, [7, 11, 13, 17])

    def test_equal_int_weights_match_split_evenly(self):
        for total in range(-40, 41):
            for count in range(1, 8):
                with self.subTest(total=total, count=count):
                    self.assertEqual(split(total, [3] * count), split_evenly(total, count))

    def test_equal_weights_of_other_types_match_split_evenly(self):
        for weights in ([0.1] * 3, [Decimal("0.3")] * 7, [Fraction(1, 3)] * 6, [1, 1.0, Decimal(1), Fraction(1)],
                        (2.5, 2.5), [1e-9] * 3, [10 ** 30] * 4):
            for total in (100, -100, 2, -2, 10 ** 12 + 1):
                with self.subTest(weights=weights, total=total):
                    self.assertEqual(split(total, weights), split_evenly(total, len(weights)))

    def test_fewer_cents_than_payers(self):
        self.assertEqual(split(2, [1] * 5), [1, 1, 0, 0, 0])
        self.assertEqual(split(-2, [1] * 5), split_evenly(-2, 5))
        self.check(2, [1, 2, 3, 4, 5])

    def test_zero_weight_pays_nothing(self):
        for total in (101, -101, 1, 7):
            with self.subTest(total=total):
                parts = self.check(total, [0, 1, 0.0, 1, Decimal(0)])
                self.assertEqual([parts[0], parts[2], parts[4]], [0, 0, 0])

    def test_very_large_totals(self):
        self.check(10 ** 20 + 1, [1, 2, 3])
        self.check(-(10 ** 20) - 1, [1, 2, 3])
        self.check(2 ** 63 + 7, [1, 1, 1, 5])

    def test_large_total_with_decimal_and_fraction_weights(self):
        self.check(10 ** 20 + 3, [Decimal("0.1"), Decimal("0.2"), Decimal("0.7")])
        self.check(10 ** 20 + 3, [Fraction(1, 3), Fraction(1, 7), Fraction(2, 9)])

    def test_weights_of_very_different_size(self):
        self.check(100, [1, 10 ** 30])
        self.check(10 ** 6, [Fraction(1, 10 ** 12), 1, 10 ** 12])
        self.check(12345, [1e-12, 1.0, 1e12])

    def test_float_weights(self):
        self.check(100, [0.1, 0.2, 0.7])
        self.check(1001, [0.1, 0.2, 0.3])
        self.check(-333, [1.5, 2.25, 0.125])

    def test_mixed_weight_types(self):
        self.check(1000, [1, 0.5, Decimal("0.25"), Fraction(1, 8)])

    def test_many_payers(self):
        self.check(123457, list(range(1, 1001)))
        self.check(-5, [1] * 999 + [1000])

    def test_random_integer_cases(self):
        rng = random.Random(20261114)
        for _ in range(300):
            total = rng.randint(-10 ** 6, 10 ** 6)
            weights = [rng.randint(0, 50) for _ in range(rng.randint(1, 12))]
            if not any(weights):
                weights[0] = 1
            self.check(total, weights)

    def test_same_input_same_result_and_tuple_accepted(self):
        weights = (3, 1, 4, 1, 5, 9, 2, 6)
        self.assertEqual(split(1001, weights), split(1001, weights))
        self.check(1001, weights)
        self.check(1001, list(weights))

    def test_total_must_be_an_integer(self):
        for total in (100.0, "100", None, Decimal("100"), Fraction(100)):
            with self.subTest(total=total):
                with self.assertRaises(ValueError):
                    split(total, [1, 1])

    def test_invalid_weights(self):
        for weights in ([], [-1, 2], [1, -0.5], [0, 0], [0.0], [float("nan"), 1], [float("inf"), 1],
                        [1, float("-inf")], [Decimal("NaN"), 1], [Decimal("Infinity"), 1], ["1", 2], [None, 1],
                        [Decimal("-1"), 3], [Fraction(-1, 2), 1]):
            with self.subTest(weights=weights):
                with self.assertRaises(ValueError):
                    split(100, weights)

    def test_split_evenly_unchanged(self):
        self.assertEqual(split_evenly(100, 3), [34, 33, 33])
        self.assertEqual(split_evenly(-100, 3), [-33, -33, -34])
        self.assertEqual(split_evenly(5, 1), [5])
        for bad in ((100, 0), (100, -1), (1.5, 2), (True, 2), (100, True), (100, 2.0)):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    split_evenly(*bad)

    def test_report_without_weights_unchanged(self):
        self.assertEqual(shares_report(100, ["ann", "bo", "cy"]), "ann: 0.34\nbo: 0.33\ncy: 0.33")
        self.assertEqual(shares_report(-100, ["ann", "bo", "cy"]), "ann: -0.33\nbo: -0.33\ncy: -0.34")
        self.assertEqual(shares_report(100, ["ann", "bo", "cy"], None), "ann: 0.34\nbo: 0.33\ncy: 0.33")

    def test_report_with_weights(self):
        self.assertEqual(shares_report(1000, ["ann", "bo"], [3, 1]), "ann: 7.50\nbo: 2.50")
        self.assertEqual(shares_report(1000, ["ann", "bo"], weights=(1, 0)), "ann: 10.00\nbo: 0.00")
        self.assertEqual(shares_report(-1000, ["ann", "bo"], [1, 4]), "ann: -2.00\nbo: -8.00")

    def test_report_needs_one_weight_per_name(self):
        for names, weights in ((["ann", "bo"], [1]), (["ann"], [1, 2]), (["ann", "bo"], [])):
            with self.subTest(names=names, weights=weights):
                with self.assertRaises(ValueError):
                    shares_report(100, names, weights)
