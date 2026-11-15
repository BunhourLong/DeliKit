"""Tests for duration.parse_duration / duration.format_duration.

Covers the rules in TASK.md: valid minimal and multi-unit cases,
fractions, oversize components, huge values, leading zeros, trimming,
and the invalid/error cases with exact exception types.
"""

import unittest

from duration import parse_duration, format_duration


class ParseValidTests(unittest.TestCase):
    def test_minimal_units(self):
        self.assertEqual(parse_duration("0s"), 0)
        self.assertEqual(parse_duration("1ms"), 1)
        self.assertEqual(parse_duration("1s"), 1000)
        self.assertEqual(parse_duration("1m"), 60000)
        self.assertEqual(parse_duration("1h"), 3600000)
        self.assertEqual(parse_duration("1d"), 86400000)

    def test_public_values(self):
        self.assertEqual(parse_duration("1h30m"), 5400000)
        self.assertEqual(parse_duration("1.5h"), 5400000)

    def test_multi_unit_all(self):
        self.assertEqual(parse_duration("1d2h3m4s5ms"), 93784005)

    def test_fraction(self):
        self.assertEqual(parse_duration("0.25s"), 250)
        self.assertEqual(parse_duration("0.001s"), 1)
        self.assertEqual(parse_duration("1.50s"), 1500)
        self.assertEqual(parse_duration("10.25m"), 615000)

    def test_oversize_components(self):
        self.assertEqual(parse_duration("90m"), 5400000)
        self.assertEqual(parse_duration("36h"), 129600000)
        self.assertEqual(parse_duration("1000ms"), 1000)

    def test_leading_zeros(self):
        self.assertEqual(parse_duration("0001h"), 3600000)
        self.assertEqual(parse_duration("007ms"), 7)
        self.assertEqual(parse_duration("0.500s"), 500)

    def test_units_may_be_skipped(self):
        self.assertEqual(parse_duration("1d1ms"), 86400001)
        self.assertEqual(parse_duration("1h1s"), 3601000)

    def test_space_trimming(self):
        self.assertEqual(parse_duration("  1h30m"), 5400000)
        self.assertEqual(parse_duration("1h30m  "), 5400000)
        self.assertEqual(parse_duration("   1h   "), 3600000)

    def test_huge_values_exact(self):
        # Integer arithmetic keeps this exact where float would not.
        huge = int("9" * 30)
        self.assertEqual(parse_duration("9" * 30 + "ms"), huge)
        self.assertEqual(parse_duration("1" + "0" * 20 + "s"), 10 ** 20 * 1000)
        self.assertEqual(parse_duration("12345678901234567890d"),
                         12345678901234567890 * 86400000)


class ParseErrorTests(unittest.TestCase):
    def assert_value_error(self, text):
        with self.assertRaises(ValueError):
            parse_duration(text)

    def test_garbage(self):
        self.assert_value_error("soon")
        self.assert_value_error("1 h")

    def test_empty_after_trim(self):
        self.assert_value_error("")
        self.assert_value_error("   ")

    def test_no_unit(self):
        self.assert_value_error("1")
        self.assert_value_error("000")

    def test_wrong_order(self):
        self.assert_value_error("30m1h")
        self.assert_value_error("1s1m")

    def test_repeated_unit(self):
        self.assert_value_error("1m1m")
        self.assert_value_error("1h1m1h")

    def test_fraction_forms(self):
        self.assert_value_error(".5s")          # no integer digits
        self.assert_value_error("1.s")          # no fraction digits
        self.assert_value_error("1.5m30s")      # fraction not on last
        self.assert_value_error("1.5.5s")       # two dots

    def test_not_whole_millisecond(self):
        self.assert_value_error("0.5ms")
        self.assert_value_error("0.0005s")

    def test_bad_characters(self):
        self.assert_value_error("-1h")
        self.assert_value_error("+1h")
        self.assert_value_error("1e3s")
        self.assert_value_error("1H")           # uppercase unit
        self.assert_value_error("1hm")          # not a unit
        self.assert_value_error("1h\t")         # non-space whitespace
        self.assert_value_error("\t1h")
        self.assert_value_error("1h\n30m")
        self.assert_value_error("1h 30m")       # space between components

    def test_type_error(self):
        for bad in (5, None, b"1h", 1.5, ["1h"], True):
            with self.assertRaises(TypeError):
                parse_duration(bad)


class FormatTests(unittest.TestCase):
    def test_zero(self):
        self.assertEqual(format_duration(0), "0s")

    def test_single_units(self):
        self.assertEqual(format_duration(1), "1ms")
        self.assertEqual(format_duration(1000), "1s")
        self.assertEqual(format_duration(60000), "1m")
        self.assertEqual(format_duration(3600000), "1h")
        self.assertEqual(format_duration(86400000), "1d")

    def test_canonical_skips_zero_units(self):
        self.assertEqual(format_duration(90000), "1m30s")
        self.assertEqual(format_duration(86400005), "1d5ms")
        self.assertEqual(format_duration(3661000), "1h1m1s")
        self.assertEqual(format_duration(59999), "59s999ms")
        self.assertEqual(format_duration(86399999), "23h59m59s999ms")

    def test_huge_exact(self):
        self.assertEqual(format_duration(10 ** 18 + 7), "11574074074d1h46m40s7ms")

    def test_negative(self):
        with self.assertRaises(ValueError):
            format_duration(-1)

    def test_type_error(self):
        for bad in (True, False, 1.0, "1", None, [1]):
            with self.assertRaises(TypeError):
                format_duration(bad)


class RoundTripTests(unittest.TestCase):
    def assert_round_trip(self, n):
        self.assertEqual(parse_duration(format_duration(n)), n)

    def test_boundaries(self):
        for n in list(range(0, 3000)) + [59998, 59999, 60000, 60001,
                                         3599999, 3600000, 3600001,
                                         86399999, 86400000, 86400001]:
            self.assert_round_trip(n)

    def test_huge(self):
        for n in (10 ** 15, 10 ** 18 + 7, 12345678901234567890 * 86400000 + 5):
            self.assert_round_trip(n)


if __name__ == "__main__":
    unittest.main()
