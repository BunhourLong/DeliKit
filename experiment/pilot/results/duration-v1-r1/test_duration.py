import unittest

from duration import format_duration, parse_duration


class ParseValid(unittest.TestCase):
    def test_mixed_units(self):
        self.assertEqual(parse_duration("1h30m"), 5_400_000)
        self.assertEqual(
            parse_duration("1d2h3m4s5ms"),
            86_400_000 + 2 * 3_600_000 + 3 * 60_000 + 4_000 + 5)

    def test_skipped_units(self):
        self.assertEqual(parse_duration("5ms"), 5)
        self.assertEqual(parse_duration("2d"), 172_800_000)
        self.assertEqual(parse_duration("1s"), 1_000)
        # s then ms is still descending order
        self.assertEqual(parse_duration("1s1ms"), 1_001)

    def test_overflow_counts(self):
        self.assertEqual(parse_duration("90m"), 5_400_000)
        self.assertEqual(parse_duration("36h"), 129_600_000)
        self.assertEqual(parse_duration("100s"), 100_000)

    def test_fractions(self):
        self.assertEqual(parse_duration("0.25s"), 250)
        self.assertEqual(parse_duration("0.001s"), 1)
        self.assertEqual(parse_duration("1.5s"), 1_500)
        self.assertEqual(parse_duration("2.5m"), 150_000)
        self.assertEqual(parse_duration("1.0ms"), 1)
        self.assertEqual(parse_duration("1.0s"), 1_000)
        self.assertEqual(parse_duration("0.0001d"), 8_640)

    def test_leading_zeros(self):
        self.assertEqual(parse_duration("007s"), 7_000)
        self.assertEqual(parse_duration("0s"), 0)
        self.assertEqual(parse_duration("00ms"), 0)
        self.assertEqual(parse_duration("000.25s"), 250)

    def test_spaces(self):
        self.assertEqual(parse_duration(" 1h30m "), 5_400_000)
        self.assertEqual(parse_duration(" 1s"), 1_000)
        self.assertEqual(parse_duration("1s "), 1_000)
        self.assertEqual(parse_duration("   1s   "), 1_000)

    def test_exact_for_long_input(self):
        # 5000 digits: beyond Python's default int<->str conversion limit.
        digits = "9" * 5000
        expected = 0
        for i in range(0, len(digits), 7):  # different chunking than impl
            chunk = digits[i:i + 7]
            expected = expected * 10 ** len(chunk) + int(chunk)
        self.assertEqual(parse_duration(digits + "ms"), expected)

    def test_large_days(self):
        digits = "1" * 100
        value = parse_duration(digits + "d")
        expected = 0
        for ch in digits:
            expected = expected * 10 + 1
        self.assertEqual(value, expected * 86_400_000)


class ParseErrors(unittest.TestCase):
    def assert_bad(self, text):
        with self.assertRaises(ValueError):
            parse_duration(text)

    def test_non_str_type(self):
        for bad in (None, 1000, 1.5, b"1s", ["1s"], True):
            with self.assertRaises(TypeError):
                parse_duration(bad)

    def test_empty(self):
        self.assert_bad("")
        self.assert_bad("   ")

    def test_garbage(self):
        for bad in ("soon", "1", "1x", "1S", "1MS", "1H", "+1s", "-1s",
                    "1..s", "s", "ms", ".5s", "1.s", "1.5.5s", "1s2",
                    "\u0661s"):  # Arabic-Indic digit one
            self.assert_bad(bad)

    def test_wrong_order_or_duplicate(self):
        for bad in ("30m1h", "1m1m", "1ms1s", "1s1m", "1ms1ms", "1d1ms1h"):
            self.assert_bad(bad)

    def test_bad_fractions(self):
        for bad in ("0.5ms", "0.0005s", "1.5ms", "1.0005s"):
            self.assert_bad(bad)

    def test_fraction_not_on_last(self):
        for bad in ("1.5h30m", "1.5h30m.5s", "0.5s1ms"):
            self.assert_bad(bad)

    def test_internal_whitespace(self):
        for bad in ("1h 30m", "1h\t30m", "1h\n30m", "\t1s", "1s\n",
                    "\u00a01s", "1\u2009s", "1h  30m"):
            self.assert_bad(bad)


class Format(unittest.TestCase):
    def test_canonical(self):
        self.assertEqual(format_duration(90_000), "1m30s")
        self.assertEqual(format_duration(0), "0s")
        self.assertEqual(format_duration(1_000), "1s")
        self.assertEqual(format_duration(59_000), "59s")
        self.assertEqual(format_duration(60_000), "1m")
        self.assertEqual(format_duration(1_500), "1s500ms")
        self.assertEqual(format_duration(3_600_000), "1h")
        self.assertEqual(format_duration(86_400_000), "1d")
        self.assertEqual(format_duration(90_061_000), "1d1h1m1s")
        self.assertEqual(format_duration(7_200_005), "2h5ms")

    def test_days_uncapped(self):
        self.assertEqual(format_duration(3 * 86_400_000), "3d")
        self.assertEqual(
            format_duration(2_000_000 * 86_400_000), "2000000d")

    def test_types(self):
        for bad in (None, "1000", 1.5, True, False, [1000]):
            with self.assertRaises(TypeError):
                format_duration(bad)
        with self.assertRaises(ValueError):
            format_duration(-1)
        with self.assertRaises(ValueError):
            format_duration(-86_400_000)

    def test_large_values_exact(self):
        value = parse_duration("9" * 60 + "d")
        text = format_duration(value)
        self.assertTrue(text.startswith("9" * 60 + "d"))
        self.assertEqual(parse_duration(text), value)


class RoundTrip(unittest.TestCase):
    def test_small_range(self):
        for n in range(0, 3_001):
            self.assertEqual(parse_duration(format_duration(n)), n)

    def test_selected_values(self):
        for n in (59_999, 60_000, 86_399_999, 86_400_000,
                  90_061_001, 1_234_567_890, 2**53, 2**60):
            self.assertEqual(parse_duration(format_duration(n)), n)

    def test_parsed_values(self):
        for text in ("1h30m", "1.5h", "90m", "36h", "0.25s", "1d2h3m4s5ms",
                     "1s1ms", "  10d  "):
            self.assertEqual(
                parse_duration(format_duration(parse_duration(text))),
                parse_duration(text))


if __name__ == "__main__":
    unittest.main()
