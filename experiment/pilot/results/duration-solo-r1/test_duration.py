"""Tests for duration.parse_duration and duration.format_duration."""

import random
import unittest

from duration import parse_duration, format_duration

DAY = 86_400_000
HOUR = 3_600_000
MINUTE = 60_000
SECOND = 1_000


class ParseValidTests(unittest.TestCase):
    def test_single_units(self):
        self.assertEqual(parse_duration("0s"), 0)
        self.assertEqual(parse_duration("0ms"), 0)
        self.assertEqual(parse_duration("1ms"), 1)
        self.assertEqual(parse_duration("5s"), 5 * SECOND)
        self.assertEqual(parse_duration("7m"), 7 * MINUTE)
        self.assertEqual(parse_duration("3h"), 3 * HOUR)
        self.assertEqual(parse_duration("2d"), 2 * DAY)

    def test_mixed_components(self):
        self.assertEqual(parse_duration("1h30m"), 5400000)
        self.assertEqual(parse_duration("2d3h4m5s6ms"),
                         2 * DAY + 3 * HOUR + 4 * MINUTE + 5 * SECOND + 6)
        self.assertEqual(parse_duration("1d0h0m0s1ms"), DAY + 1)

    def test_units_may_be_skipped(self):
        self.assertEqual(parse_duration("1d1ms"), DAY + 1)
        self.assertEqual(parse_duration("3s"), 3 * SECOND)

    def test_component_may_exceed_next_larger_unit(self):
        self.assertEqual(parse_duration("90m"), 90 * MINUTE)
        self.assertEqual(parse_duration("36h"), 36 * HOUR)
        self.assertEqual(parse_duration("1000s"), 1000 * SECOND)

    def test_fractions_on_last_component(self):
        self.assertEqual(parse_duration("1.5h"), 5400000)
        self.assertEqual(parse_duration("0.25s"), 250)
        self.assertEqual(parse_duration("1h30.5m"), HOUR + 30 * MINUTE + 30 * SECOND)
        self.assertEqual(parse_duration("10.001s"), 10 * SECOND + 1)

    def test_fraction_that_is_whole_milliseconds(self):
        self.assertEqual(parse_duration("0.001s"), 1)
        self.assertEqual(parse_duration("0.010s"), 10)
        self.assertEqual(parse_duration("1.000s"), SECOND)

    def test_leading_and_trailing_ascii_spaces_ignored(self):
        self.assertEqual(parse_duration(" 1h "), HOUR)
        self.assertEqual(parse_duration("   2s   "), 2 * SECOND)

    def test_leading_zeros(self):
        self.assertEqual(parse_duration("007s"), 7 * SECOND)
        self.assertEqual(parse_duration("0.50s"), 500)

    def test_exact_for_very_long_input(self):
        text = "1" + "0" * 30 + "d"
        self.assertEqual(parse_duration(text), 10 ** 30 * DAY)
        self.assertEqual(parse_duration("9" * 40 + "ms"), 10 ** 40 - 1)


class ParseInvalidTests(unittest.TestCase):
    def assert_invalid(self, text):
        with self.assertRaises(ValueError):
            parse_duration(text)

    def test_empty_and_blank(self):
        self.assert_invalid("")
        self.assert_invalid("   ")
        self.assert_invalid("\t")

    def test_no_other_whitespace_anywhere(self):
        self.assert_invalid("1h 30m")
        self.assert_invalid("\t1h")
        self.assert_invalid("1h\n")
        self.assert_invalid("1h\t30m")
        self.assert_invalid("\u00a01s")
        self.assert_invalid("1\u00a0s")

    def test_bare_number_without_unit(self):
        self.assert_invalid("000")
        self.assert_invalid("0")

    def test_unknown_text(self):
        self.assert_invalid("soon")
        self.assert_invalid("h")
        self.assert_invalid("1")
        self.assert_invalid("1.")
        self.assert_invalid("1h.")

    def test_unit_order(self):
        self.assert_invalid("30m1h")
        self.assert_invalid("1m1m")
        self.assert_invalid("1h1h")
        self.assert_invalid("1s1m")
        self.assert_invalid("1ms1s")
        self.assert_invalid("1hms")

    def test_fraction_shape(self):
        self.assert_invalid(".5s")
        self.assert_invalid("1.s")
        self.assert_invalid("1..5s")
        self.assert_invalid("1.5.0s")
        self.assert_invalid("1,5s")

    def test_fraction_only_on_last_component(self):
        self.assert_invalid("1.5h30m")
        self.assert_invalid("1.5s10ms")

    def test_not_whole_milliseconds(self):
        self.assert_invalid("0.0005s")
        self.assert_invalid("0.5ms")
        self.assert_invalid("1.5ms")
        self.assert_invalid("0.0001s")

    def test_case_and_signs(self):
        self.assert_invalid("1H")
        self.assert_invalid("1S")
        self.assert_invalid("+1s")
        self.assert_invalid("-1s")

    def test_non_ascii_digits(self):
        self.assert_invalid("\u0661s")  # Arabic-Indic one
        self.assert_invalid("\u0661.\u0665s")

    def test_type_errors(self):
        for value in (5, None, b"1s", ["1s"], 1.5, True, False):
            with self.assertRaises(TypeError):
                parse_duration(value)


class FormatTests(unittest.TestCase):
    def test_zero(self):
        self.assertEqual(format_duration(0), "0s")

    def test_canonical_forms(self):
        self.assertEqual(format_duration(90000), "1m30s")
        self.assertEqual(format_duration(1), "1ms")
        self.assertEqual(format_duration(1000), "1s")
        self.assertEqual(format_duration(HOUR), "1h")
        self.assertEqual(format_duration(DAY), "1d")
        self.assertEqual(format_duration(5400000), "1h30m")
        self.assertEqual(format_duration(DAY + HOUR + MINUTE + SECOND + 1),
                         "1d1h1m1s1ms")

    def test_counts_below_next_larger_unit_except_days(self):
        self.assertEqual(format_duration(DAY - 1), "23h59m59s999ms")
        self.assertEqual(format_duration(36 * HOUR), "1d12h")
        self.assertEqual(format_duration(90 * MINUTE), "1h30m")

    def test_round_trip(self):
        samples = list(range(0, 3000)) + [
            DAY - 1, DAY, DAY + 1, 36 * HOUR, 90 * MINUTE, 10 ** 12 + 7,
        ]
        rng = random.Random(20261113)
        samples += [rng.randrange(0, 10 ** 15) for _ in range(200)]
        for n in samples:
            with self.subTest(n=n):
                self.assertEqual(parse_duration(format_duration(n)), n)

    def test_value_errors(self):
        for value in (-1, -10 ** 9):
            with self.assertRaises(ValueError):
                format_duration(value)

    def test_type_errors(self):
        for value in (1.5, "5", None, b"5", [5], True, False, 5.0):
            with self.assertRaises(TypeError):
                format_duration(value)


if __name__ == "__main__":
    unittest.main()
