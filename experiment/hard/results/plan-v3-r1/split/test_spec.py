import unittest
from decimal import Decimal
from fractions import Fraction

from billing.report import shares_report
from billing.split import split, split_evenly


class SplitWeightedTests(unittest.TestCase):
    def test_public_case(self):
        self.assertEqual(split(100, [1, 1, 2]), [25, 25, 50])

    def test_returns_one_part_per_payer_in_order(self):
        self.assertEqual(split(100, [2, 1]), [67, 33])
        self.assertEqual(split(100, (1, 2, 1)), [25, 50, 25])

    def test_parts_sum_to_total_positive(self):
        for total in (0, 1, 2, 3, 7, 100, 101, 999):
            for weights in ([1, 1, 1], [1, 2, 3], [7], [0, 5, 5], [1, 1, 1, 1, 1]):
                with self.subTest(total=total, weights=weights):
                    self.assertEqual(sum(split(total, weights)), total)

    def test_parts_sum_to_total_negative_credit_notes(self):
        for total in (-1, -2, -3, -7, -100, -101, -999):
            for weights in ([1, 1, 1], [1, 2, 3], [7], [0, 5, 5], [1, 1, 1, 1, 1]):
                with self.subTest(total=total, weights=weights):
                    self.assertEqual(sum(split(total, weights)), total)

    def test_parts_sum_to_total_fractional_weights(self):
        weights = [Fraction(1, 3), 0.5, Decimal("2.25"), 1, Fraction(7, 2)]
        for total in (13, -13, 101, -101, 1_000_001, -1_000_001):
            with self.subTest(total=total):
                self.assertEqual(sum(split(total, weights)), total)

    def test_deviation_below_one_cent(self):
        weights = [1, 2, 3, 0, Fraction(1, 3), Decimal("0.7"), 0.9]
        total_weight = sum(Fraction(w) for w in weights)
        for total in (7, -7, 100, -100, 1234, -1234, 999_999, -999_999):
            parts = split(total, weights)
            for part, w in zip(parts, weights):
                with self.subTest(total=total, weight=w):
                    exact = Fraction(total) * Fraction(w) / total_weight
                    self.assertLess(abs(part - exact), 1)

    def test_zero_weight_payer_pays_nothing(self):
        self.assertEqual(split(100, [0, 1, 1]), [0, 50, 50])
        self.assertEqual(split(-100, [0, 1, 1]), [0, -50, -50])
        self.assertEqual(split(101, [3, 0, 1]), [76, 0, 25])

    def test_equal_weights_match_split_evenly_positive(self):
        for count in range(1, 7):
            for total in (0, 1, 2, 7, 100, 101):
                with self.subTest(count=count, total=total):
                    self.assertEqual(
                        split(total, [4] * count), split_evenly(total, count)
                    )

    def test_equal_weights_match_split_evenly_negative(self):
        for count in range(1, 7):
            for total in (-1, -2, -7, -100, -101):
                with self.subTest(count=count, total=total):
                    self.assertEqual(
                        split(total, [4] * count), split_evenly(total, count)
                    )

    def test_equal_weights_documented_examples(self):
        self.assertEqual(split(100, [1, 1, 1]), [34, 33, 33])
        self.assertEqual(split(-100, [1, 1, 1]), [-33, -33, -34])

    def test_deterministic(self):
        weights = [1, 2, Decimal("0.5"), Fraction(3, 4), 0.1]
        first = split(1234, weights)
        for _ in range(5):
            self.assertEqual(split(1234, weights), first)
        self.assertEqual(split(-1234, tuple(weights)), split(-1234, list(weights)))

    def test_single_payer_gets_whole_total(self):
        self.assertEqual(split(100, [5]), [100])
        self.assertEqual(split(-100, [5]), [-100])
        self.assertEqual(split(0, [5]), [0])


class SplitErrorTests(unittest.TestCase):
    def assertValueError(self, callable_, *args):
        with self.assertRaises(ValueError):
            callable_(*args)

    def test_total_not_an_integer(self):
        for total in ("100", 100.0, Decimal(100), Fraction(100), None, True, False):
            with self.subTest(total=total):
                self.assertValueError(split, total, [1])

    def test_no_weights(self):
        self.assertValueError(split, 100, [])
        self.assertValueError(split, 100, ())

    def test_weights_not_a_list_or_tuple(self):
        self.assertValueError(split, 100, "12")
        self.assertValueError(split, 100, None)

    def test_negative_weight(self):
        self.assertValueError(split, 100, [1, -1])
        self.assertValueError(split, 100, [-0.5, 1])
        self.assertValueError(split, 100, [Decimal("-1"), 1])
        self.assertValueError(split, 100, [Fraction(-1, 2), 1])

    def test_non_finite_float_weight(self):
        self.assertValueError(split, 100, [1, float("nan")])
        self.assertValueError(split, 100, [1, float("inf")])
        self.assertValueError(split, 100, [1, float("-inf")])

    def test_non_finite_decimal_weight(self):
        self.assertValueError(split, 100, [1, Decimal("NaN")])
        self.assertValueError(split, 100, [1, Decimal("Infinity")])
        self.assertValueError(split, 100, [1, Decimal("-Infinity")])

    def test_weight_not_a_number(self):
        for weight in ("1", None, [1], 1 + 0j, True, False):
            with self.subTest(weight=weight):
                self.assertValueError(split, 100, [1, weight])

    def test_all_zero_weights(self):
        self.assertValueError(split, 100, [0])
        self.assertValueError(split, 100, [0, 0, 0])
        self.assertValueError(split, 100, [0.0, Decimal(0), Fraction(0)])

    def test_split_evenly_behaviour_unchanged(self):
        self.assertEqual(split_evenly(100, 3), [34, 33, 33])
        self.assertEqual(split_evenly(-100, 3), [-33, -33, -34])


class SharesReportTests(unittest.TestCase):
    def test_without_weights_unchanged(self):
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
            shares_report(-100, ["ann", "bo", "cy"], [1, 1, 1]),
            "ann: -0.33\nbo: -0.33\ncy: -0.34",
        )

    def test_with_weights_zero_weight_payer(self):
        self.assertEqual(
            shares_report(100, ["ann", "bo"], [0, 1]), "ann: 0.00\nbo: 1.00"
        )

    def test_wrong_length_weights_raise(self):
        for weights in ([1], [1, 1, 2], []):
            with self.subTest(weights=weights):
                with self.assertRaises(ValueError):
                    shares_report(100, ["ann", "bo"], weights)

    def test_weights_not_a_list_or_tuple_raise(self):
        with self.assertRaises(ValueError):
            shares_report(100, ["ann"], 5)
        with self.assertRaises(ValueError):
            shares_report(100, ["a", "b"], iter([1, 2]))
        with self.assertRaises(ValueError):
            shares_report(100, ["ann"], "5")

    def test_empty_weights_raise(self):
        with self.assertRaises(ValueError):
            shares_report(100, ["ann"], ())

    def test_parts_are_ints_with_weights(self):
        parts = split(100, [1, 2])
        for part in parts:
            self.assertIs(type(part), int)

    def test_huge_total_equal_weights(self):
        self.assertEqual(
            split(10**18, [1, 1, 1]),
            [333333333333333334, 333333333333333333, 333333333333333333],
        )

    def test_all_zero_weights_via_report_raise(self):
        with self.assertRaises(ValueError):
            shares_report(100, ["ann", "bo"], weights=[0, 0])

    def test_weights_passed_by_name_positionally_third(self):
        self.assertEqual(
            shares_report(300, ["ann", "bo"], weights=[1, 2]),
            "ann: 1.00\nbo: 2.00",
        )


if __name__ == "__main__":
    unittest.main()
