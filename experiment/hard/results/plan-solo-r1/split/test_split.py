import unittest
from decimal import Decimal
from fractions import Fraction

from billing.report import shares_report
from billing.split import split, split_evenly


class PublicTests(unittest.TestCase):
    def test_split_evenly(self):
        self.assertEqual(split_evenly(100, 3), [34, 33, 33])

    def test_report(self):
        self.assertEqual(
            shares_report(100, ["ann", "bo", "cy"]), "ann: 0.34\nbo: 0.33\ncy: 0.33"
        )

    def test_weighted_split(self):
        self.assertEqual(split(100, [1, 1, 2]), [25, 25, 50])


class BasicSplitTests(unittest.TestCase):
    def test_single_payer(self):
        self.assertEqual(split(12345, [7]), [12345])
        self.assertEqual(split(-12345, [1]), [-12345])

    def test_credit_note(self):
        self.assertEqual(split(-100, [1, 1, 2]), [-25, -25, -50])

    def test_zero_total(self):
        self.assertEqual(split(0, [1, 2, 3]), [0, 0, 0])

    def test_zero_weight_pays_nothing(self):
        self.assertEqual(split(100, [0, 1]), [0, 100])
        self.assertEqual(split(101, [0, 1, 1]), [0, 51, 50])

    def test_tuple_weights(self):
        self.assertEqual(split(100, (1, 1, 2)), [25, 25, 50])

    def test_number_types(self):
        self.assertEqual(split(100, [Decimal("1"), Fraction(1), 2]), [25, 25, 50])
        self.assertEqual(split(100, [0.5, 0.5]), [50, 50])


class InvariantTests(unittest.TestCase):
    CASES = [
        (100, [1, 1, 2]),
        (100, [1, 1, 1]),
        (101, [1, 1, 1]),
        (99, [1, 1, 1]),
        (-5, [1, 1, 1]),
        (-7, [2, 3]),
        (1, [1, 1, 1, 1]),
        (1, [3, 7]),
        (2, [3, 7]),
        (1000, [7, 11, 13]),
        (999, [7, 11, 13]),
        (-1000, [7, 11, 13]),
        (37, [1, 0, 2]),
        (-37, [0, 1]),
        (123456789, [3, 5, 7, 9, 11]),
        (10, [1.0, 3.0]),
        (7, [Decimal("0.1"), Fraction(3, 7)]),
        (50, [Fraction(1, 3), Fraction(2, 3)]),
        (100, [Decimal("0.15"), Decimal("0.35")]),
        (13, [0.1, 0.2, 0.3]),
        (-13, [0.1, 0.2, 0.3]),
        (5, [1000000, 1]),
        (-5, [1000000, 1]),
    ]

    def check(self, total, weights):
        parts = split(total, weights)
        self.assertEqual(len(parts), len(weights))
        self.assertEqual(sum(parts), total)
        exact = [
            Fraction(total) * Fraction(weight) / sum(Fraction(w) for w in weights)
            for weight in weights
        ]
        for part, share, weight in zip(parts, exact, weights):
            self.assertLess(abs(Fraction(part) - share), 1)
            if weight == 0:
                self.assertEqual(part, 0)

    def test_parts_sum_and_stay_close(self):
        for total, weights in self.CASES:
            self.check(total, weights)

    def test_brute_force_small_cases(self):
        for total in range(-12, 13):
            for weights in ([1], [1, 1], [1, 2], [3, 5], [1, 1, 1], [2, 2, 3], [0, 1, 1]):
                self.check(total, weights)

    def test_deterministic(self):
        for total, weights in self.CASES:
            self.assertEqual(split(total, weights), split(total, weights))

    def test_equal_weights_match_split_evenly(self):
        for total in range(-25, 26):
            for count in (1, 2, 3, 5, 8):
                self.assertEqual(split(total, [2] * count), split_evenly(total, count))
        self.assertEqual(
            split(101, [0.5] * 4), split_evenly(101, 4)
        )


class ErrorTests(unittest.TestCase):
    def test_bad_totals(self):
        for bad in (10.0, "10", None, True, Decimal(10), Fraction(10)):
            with self.assertRaises(ValueError):
                split(bad, [1, 1])

    def test_no_weights(self):
        for bad in ([], ()):
            with self.assertRaises(ValueError):
                split(100, bad)

    def test_weights_must_be_list_or_tuple(self):
        for bad in ("12", {"a": 1}, 3, None, {1, 2}):
            with self.assertRaises(ValueError):
                split(100, bad)

    def test_negative_weights(self):
        for bad in (-1, -0.5, Decimal("-1"), Fraction(-1, 2)):
            with self.assertRaises(ValueError):
                split(100, [1, bad])

    def test_non_finite_weights(self):
        for bad in (float("inf"), float("-inf"), float("nan"),
                    Decimal("Infinity"), Decimal("-Infinity"), Decimal("NaN")):
            with self.assertRaises(ValueError):
                split(100, [1, bad])

    def test_bad_weight_types(self):
        for bad in ("1", True, [1], None):
            with self.assertRaises(ValueError):
                split(100, [1, bad])

    def test_all_zero_weights(self):
        with self.assertRaises(ValueError):
            split(100, [0, 0.0, Decimal(0), Fraction(0)])


class ReportTests(unittest.TestCase):
    def test_weighted_report(self):
        self.assertEqual(
            shares_report(100, ["ann", "bo", "cy"], [1, 1, 2]),
            "ann: 0.25\nbo: 0.25\ncy: 0.50",
        )

    def test_weighted_report_credit_note(self):
        self.assertEqual(
            shares_report(-100, ["ann", "bo"], [3, 1]),
            "ann: -0.75\nbo: -0.25",
        )

    def test_weight_count_mismatch(self):
        with self.assertRaises(ValueError):
            shares_report(100, ["ann", "bo"], [1, 1, 2])
        with self.assertRaises(ValueError):
            shares_report(100, ["ann"], [1, 1])

    def test_no_weights_unchanged(self):
        self.assertEqual(
            shares_report(100, ["ann", "bo", "cy"]), "ann: 0.34\nbo: 0.33\ncy: 0.33"
        )
        self.assertEqual(shares_report(101, ["a"]), "a: 1.01")
        with self.assertRaises(ValueError):
            shares_report(100, [])


if __name__ == "__main__":
    unittest.main()
