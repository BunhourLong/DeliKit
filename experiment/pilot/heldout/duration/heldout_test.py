import unittest
from duration import parse_duration, format_duration


class HeldOut(unittest.TestCase):
    def bad(self, *texts):
        for text in texts:
            with self.subTest(text=text), self.assertRaises(ValueError):
                parse_duration(text)

    def test_single_units(self):
        self.assertEqual(parse_duration("1d"), 86400000)
        self.assertEqual(parse_duration("1h"), 3600000)
        self.assertEqual(parse_duration("1m"), 60000)
        self.assertEqual(parse_duration("1s"), 1000)
        self.assertEqual(parse_duration("1ms"), 1)

    def test_compound_and_skipped_units(self):
        self.assertEqual(parse_duration("1d2h3m4s5ms"), 93784005)
        self.assertEqual(parse_duration("5m5ms"), 300005)
        self.assertEqual(parse_duration("1s5ms"), 1005)
        self.assertEqual(parse_duration("2d5ms"), 172800005)

    def test_component_may_exceed_next_unit(self):
        self.assertEqual(parse_duration("90m"), 5400000)
        self.assertEqual(parse_duration("36h"), 129600000)
        self.assertEqual(parse_duration("1h90m"), 9000000)

    def test_order_and_duplicates(self):
        self.bad("30m1h", "1m1m", "1ms1s", "1s1s", "1h1d", "1ms1ms", "1m1h1s")

    def test_fraction_only_on_last_component(self):
        self.assertEqual(parse_duration("1h1.5m"), 3690000)
        self.assertEqual(parse_duration("0.25s"), 250)
        self.bad("1.5h30m", "0.5s1ms", "1.5h0.5m")

    def test_malformed_fraction(self):
        self.bad(".5s", "1.s", "1..5s", "1.5.5s", "1.h", ".s")

    def test_whole_milliseconds(self):
        self.assertEqual(parse_duration("0.001s"), 1)
        self.assertEqual(parse_duration("1.0ms"), 1)
        self.assertEqual(parse_duration("0.000ms"), 0)
        self.bad("0.0005s", "0.5ms", "1.0001s", "0.0000001d")

    def test_fractions_are_exact(self):
        self.assertEqual(parse_duration("1.005s"), 1005)
        self.assertEqual(parse_duration("0.1s"), 100)
        self.assertEqual(parse_duration("1.1h"), 3960000)
        self.assertEqual(parse_duration("0.3m"), 18000)
        self.assertEqual(parse_duration("0.07m"), 4200)

    def test_tiny_fraction_is_not_rounded_away(self):
        self.bad("1.0000000000000000000000001s", "0.00000000000000000000000000001ms")

    def test_huge_values_are_exact(self):
        n = 123456789012345678901234567890
        self.assertEqual(parse_duration("%dd" % n), n * 86400000)
        self.assertEqual(parse_duration("%d.5s" % n), n * 1000 + 500)
        self.assertEqual(parse_duration("9" * 400 + "ms"), int("9" * 400))

    def test_only_plain_ascii_digits(self):
        self.bad("1_000s", "١s", "１s", "+1s", "-1s", "1e3s", "0x10s",
                 "1,5s", "1.٥s", "²s")

    def test_whitespace(self):
        self.assertEqual(parse_duration("  1s  "), 1000)
        self.bad("1 s", "1s 1ms", "\t1s", "1s\n", "1s\t", "\n1s", "1h 30m",
                 " 1s")

    def test_empty_and_incomplete(self):
        self.bad("", "   ", "s", "1", "ms", "1x", "1D", "1H", "1MS", "1Ms", "1m1")

    def test_leading_zeros_and_zero(self):
        self.assertEqual(parse_duration("007s"), 7000)
        self.assertEqual(parse_duration("0s"), 0)
        self.assertEqual(parse_duration("0d0h0m0s0ms"), 0)

    def test_parse_type_errors(self):
        for value in (None, 5, 1.5, b"1s", ["1s"]):
            with self.subTest(value=value), self.assertRaises(TypeError):
                parse_duration(value)

    def test_format(self):
        self.assertEqual(format_duration(0), "0s")
        self.assertEqual(format_duration(1), "1ms")
        self.assertEqual(format_duration(1000), "1s")
        self.assertEqual(format_duration(3600000), "1h")
        self.assertEqual(format_duration(90061001), "1d1h1m1s1ms")
        self.assertEqual(format_duration(86400000 * 400), "400d")
        self.assertEqual(format_duration(86400000 + 5), "1d5ms")

    def test_format_errors(self):
        for value in (True, False, 1.0, "1", None):
            with self.subTest(value=value), self.assertRaises(TypeError):
                format_duration(value)
        with self.assertRaises(ValueError):
            format_duration(-1)

    def test_round_trip(self):
        for n in list(range(0, 5000, 7)) + [59999, 60000, 86399999, 86400000,
                                           10 ** 40 + 7, 2 ** 200 + 1]:
            with self.subTest(n=n):
                self.assertEqual(parse_duration(format_duration(n)), n)


if __name__ == "__main__":
    unittest.main(verbosity=2)
