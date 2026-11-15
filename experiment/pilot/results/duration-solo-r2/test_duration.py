"""Behaviour tests for duration.parse_duration and duration.format_duration."""

import random
import unittest

from duration import format_duration, parse_duration

MS = {
    "ms": 1,
    "s": 1_000,
    "m": 60_000,
    "h": 3_600_000,
    "d": 86_400_000,
}


class ParseDurationTests(unittest.TestCase):
    def test_single_units(self):
        self.assertEqual(parse_duration("0s"), 0)
        self.assertEqual(parse_duration("7ms"), 7)
        self.assertEqual(parse_duration("1000ms"), 1000)
        self.assertEqual(parse_duration("1s"), MS["s"])
        self.assertEqual(parse_duration("90m"), 90 * MS["m"])
        self.assertEqual(parse_duration("36h"), 36 * MS["h"])
        self.assertEqual(parse_duration("2d"), 2 * MS["d"])

    def test_mixed_components(self):
        self.assertEqual(parse_duration("1h30m"), 5_400_000)
        self.assertEqual(
            parse_duration("2d3h4m5s6ms"),
            2 * MS["d"] + 3 * MS["h"] + 4 * MS["m"] + 5 * MS["s"] + 6,
        )
        self.assertEqual(parse_duration("1d10s"), MS["d"] + 10_000)

    def test_descending_order_enforced(self):
        with self.assertRaises(ValueError):
            parse_duration("30m1h")
        with self.assertRaises(ValueError):
            parse_duration("1s1m")
        with self.assertRaises(ValueError):
            parse_duration("1m1m")

    def test_fractions(self):
        self.assertEqual(parse_duration("1.5h"), 5_400_000)
        self.assertEqual(parse_duration("0.25s"), 250)
        self.assertEqual(parse_duration("0.001s"), 1)
        self.assertEqual(parse_duration("1.50s"), 1_500)
        self.assertEqual(parse_duration("1.000s"), 1_000)
        self.assertEqual(parse_duration("90.5m"), 5_430_000)
        self.assertEqual(parse_duration("1.5d"), 129_600_000)
        self.assertEqual(parse_duration("1h30.5m"), 5_430_000)

    def test_fraction_must_be_on_last_component(self):
        with self.assertRaises(ValueError):
            parse_duration("1.5h30m")
        with self.assertRaises(ValueError):
            parse_duration("1.5d1h")

    def test_total_must_be_whole_milliseconds(self):
        with self.assertRaises(ValueError):
            parse_duration("0.0005s")
        with self.assertRaises(ValueError):
            parse_duration("0.5ms")
        with self.assertRaises(ValueError):
            parse_duration("1.5ms")

    def test_leading_zeros(self):
        self.assertEqual(parse_duration("007d"), 7 * MS["d"])
        self.assertEqual(parse_duration("0" * 25 + "1s"), MS["s"])
        self.assertEqual(parse_duration("0.010s"), 10)

    def test_no_upper_limit_exact_result(self):
        value = int("9" * 30)
        self.assertEqual(parse_duration("9" * 30 + "d"), value * MS["d"])
        self.assertEqual(parse_duration("9" * 30 + "ms"), value)

    def test_space_handling(self):
        self.assertEqual(parse_duration("  1h30m  "), 5_400_000)
        self.assertEqual(parse_duration("   1s"), MS["s"])

    def test_other_whitespace_rejected(self):
        for bad in ("1h 30m", "\t1h", "1h\n", "1h\r", "1h\u00a0", " 1h\u200310s"):
            with self.assertRaises(ValueError):
                parse_duration(bad)

    def test_invalid_text(self):
        for bad in (
            "",
            "   ",
            "soon",
            "1",
            "1h30",
            ".5s",
            "1.s",
            "1..5s",
            "1h..5m",
            "1H",
            "1S",
            "1MS",
            "1m s",
            "-1h",
            "+1h",
            "1.5",
            "s",
            "ms",
            "1h.",
            "1h.5",
            "\u0665s",
            "1\u0665s",
        ):
            with self.assertRaises(ValueError):
                parse_duration(bad)

    def test_type_error(self):
        for bad in (None, 5, 1.5, True, False, b"1s", ["1s"]):
            with self.assertRaises(TypeError):
                parse_duration(bad)


class FormatDurationTests(unittest.TestCase):
    def test_canonical_forms(self):
        self.assertEqual(format_duration(0), "0s")
        self.assertEqual(format_duration(1), "1ms")
        self.assertEqual(format_duration(999), "999ms")
        self.assertEqual(format_duration(1_000), "1s")
        self.assertEqual(format_duration(1_001), "1s1ms")
        self.assertEqual(format_duration(90_000), "1m30s")
        self.assertEqual(format_duration(90_061), "1m30s61ms")
        self.assertEqual(format_duration(5_400_000), "1h30m")
        self.assertEqual(format_duration(86_400_000), "1d")
        self.assertEqual(format_duration(86_400_001), "1d1ms")
        self.assertEqual(format_duration(86_461_000), "1d1m1s")
        self.assertEqual(format_duration(123_456_789), "1d10h17m36s789ms")

    def test_counts_bounded_by_next_larger_unit(self):
        # 60s never appears: it carries into minutes; days may exceed 1.
        self.assertEqual(format_duration(60_000), "1m")
        self.assertEqual(format_duration(3_600_000), "1h")
        self.assertEqual(format_duration(2 * MS["d"] + 5 * MS["h"]), "2d5h")

    def test_type_error(self):
        for bad in (None, 1.0, 1.5, "1", True, False, [1]):
            with self.assertRaises(TypeError):
                format_duration(bad)

    def test_negative_raises(self):
        with self.assertRaises(ValueError):
            format_duration(-1)


class RoundTripTests(unittest.TestCase):
    def test_roundtrip_fixed_values(self):
        for n in (
            0,
            1,
            7,
            999,
            1_000,
            1_001,
            59_999,
            60_000,
            90_061,
            3_599_999,
            3_600_000,
            86_399_999,
            86_400_000,
            86_400_001,
            123_456_789,
            10 ** 12 + 123,
        ):
            self.assertEqual(parse_duration(format_duration(n)), n)

    def test_roundtrip_random_values(self):
        rng = random.Random(20261113)
        for _ in range(200):
            n = rng.randrange(0, 10 ** 15)
            self.assertEqual(parse_duration(format_duration(n)), n)


if __name__ == "__main__":
    unittest.main()
