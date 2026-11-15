import unittest
from decimal import Decimal
from fractions import Fraction

from billing.report import shares_report
from billing.split import split, split_evenly


def exact_shares(total_cents, weights):
    """The exact proportional share of each payer, as Fractions."""
    exact = [Fraction(weight) for weight in weights]
    total_weight = sum(exact)
    return [Fraction(total_cents) * weight / total_weight for weight in exact]


class SplitBehaviourTests(unittest.TestCase):
    def test_basic_proportions(self):
        self.assertEqual(split(100, [1, 1, 2]), [25, 25, 50])
        self.assertEqual(split(100, [1, 3]), [25, 75])
        self.assertEqual(split(101, [1, 3]), [25, 76])
        self.assertEqual(split(100, (1, 1, 2)), [25, 25, 50])

    def test_floor_area_example(self):
        # 350 split by floor area 10 / 15 / 25 m^2.
        self.assertEqual(split(350, [10, 15, 25]), [70, 105, 175])

    def test_zero_weight_pays_nothing(self):
        self.assertEqual(split(100, [0, 1, 1]), [0, 50, 50])
        self.assertEqual(split(-100, [1, 0, 1]), [-50, 0, -50])
        self.assertEqual(split(7, [0, 0, 5]), [0, 0, 7])

    def test_single_payer(self):
        self.assertEqual(split(123, [42]), [123])
        self.assertEqual(split(-123, [42]), [-123])

    def test_parts_sum_to_total_and_stay_within_a_cent(self):
        weight_sets = [
            [1],
            [1, 1],
            [1, 2],
            [2, 1],
            [1, 1, 1],
            [0, 1, 2],
            [7, 0, 3],
            [1, 2, 3, 5, 8],
            [Fraction(1, 3), Fraction(2, 3)],
            [Decimal("0.1"), Decimal("0.9")],
            [Decimal("2.5"), 1, Fraction(9, 4)],
            [0.3, 0.3, 0.4],
            [10 ** 12, 1],
        ]
        totals = [-1000, -123, -7, -2, -1, 0, 1, 2, 7, 123, 1000]
        for total in totals:
            for weights in weight_sets:
                parts = split(total, weights)
                self.assertEqual(sum(parts), total, (total, weights))
                for index, (part, share) in enumerate(zip(parts, exact_shares(total, weights))):
                    self.assertLess(abs(Fraction(part) - share), 1, (total, weights, index))
                    if Fraction(weights[index]) == 0:
                        self.assertEqual(part, 0, (total, weights, index))

    def test_equal_weights_match_split_evenly(self):
        for total in [-7, -1, 0, 1, 5, 100, 999]:
            for weights in ([1, 1, 1], (2, 2, 2), [0.5, 0.5, 0.5], [Fraction(1, 3)] * 3):
                self.assertEqual(split(total, weights), split_evenly(total, 3), (total, weights))

    def test_deterministic(self):
        weights = [Decimal("0.1"), 0.3, Fraction(5, 7)]
        self.assertEqual(split(1234, weights), split(1234, weights))
        self.assertEqual(split(-987, weights), split(-987, weights))

    def test_tie_goes_to_earlier_payer(self):
        self.assertEqual(split(1, [1, 1, 1]), [1, 0, 0])
        self.assertEqual(split(-1, [1, 1, 1]), [0, 0, -1])

    def test_total_must_be_integer(self):
        for bad in (10.0, "10", None, True, Decimal(10)):
            with self.assertRaises(ValueError):
                split(bad, [1, 1])

    def test_weights_container(self):
        for bad in ("ab", 5, None, {1, 2}, 1.5):
            with self.assertRaises(ValueError):
                split(100, bad)
        with self.assertRaises(ValueError):
            split(100, [])
        with self.assertRaises(ValueError):
            split(100, ())

    def test_rejected_weights(self):
        bad_weights = [
            [-1, 1],
            [1, -1],
            [1, "x"],
            [1, None],
            [1, 2.5j],
            [True, 1],
            [float("nan")],
            [float("inf"), 1],
            [float("-inf"), 1],
            [Decimal("NaN")],
            [Decimal("Infinity")],
            [Decimal("-1")],
            (float("nan"),),
        ]
        for weights in bad_weights:
            with self.assertRaises(ValueError):
                split(100, weights)

    def test_all_zero_weights(self):
        for weights in ([0, 0], (0,), [0, 0, 0], [0.0, Decimal(0), Fraction(0)]):
            with self.assertRaises(ValueError):
                split(100, weights)


class ReportWeightTests(unittest.TestCase):
    def test_report_with_weights(self):
        self.assertEqual(shares_report(100, ["ann", "bo"], [1, 3]), "ann: 0.25\nbo: 0.75")
        self.assertEqual(shares_report(100, ["ann", "bo"], [3, 1]), "ann: 0.75\nbo: 0.25")
        self.assertEqual(shares_report(100, ("ann", "bo"), (1, 0)), "ann: 1.00\nbo: 0.00")

    def test_report_with_mixed_weight_types(self):
        weights = [Decimal("0.25"), Fraction(1, 4), 0.5]
        self.assertEqual(shares_report(100, ["a", "b", "c"], weights), "a: 0.25\nb: 0.25\nc: 0.50")

    def test_report_without_weights_unchanged(self):
        self.assertEqual(shares_report(100, ["ann", "bo", "cy"]), "ann: 0.34\nbo: 0.33\ncy: 0.33")
        self.assertEqual(shares_report(-100, ["ann", "bo"]), "ann: -0.50\nbo: -0.50")

    def test_report_weight_count_mismatch(self):
        with self.assertRaises(ValueError):
            shares_report(100, ["ann", "bo"], [1, 2, 3])
        with self.assertRaises(ValueError):
            shares_report(100, ["ann", "bo", "cy"], [1, 2])
        with self.assertRaises(ValueError):
            shares_report(100, ["ann"], [])
        with self.assertRaises(ValueError):
            shares_report(100, [], [1])

    def test_report_with_weights_propagates_split_errors(self):
        with self.assertRaises(ValueError):
            shares_report(100, ["ann", "bo"], [0, 0])
        with self.assertRaises(ValueError):
            shares_report(100, ["ann", "bo"], [-1, 1])


if __name__ == "__main__":
    unittest.main()
