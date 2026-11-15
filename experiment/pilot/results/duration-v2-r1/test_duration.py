import unittest

from duration import parse_duration, format_duration


class ParseTypeErrors(unittest.TestCase):
    """R1: arg must be str, no coercion."""

    def test_type_errors(self):
        for bad in (123, None, b"1h", True, 1.5):
            with self.subTest(repr(bad)):
                with self.assertRaises(TypeError):
                    parse_duration(bad)


class ParseEmptyAndTrim(unittest.TestCase):
    """R2, R3: only ASCII-space trimming; one or more components."""

    def test_empty(self):
        for text in ("", " ", "   "):
            with self.subTest(repr(text)):
                with self.assertRaises(ValueError):
                    parse_duration(text)

    def test_ascii_space_trim(self):
        self.assertEqual(parse_duration(" 1h30m "), 5400000)
        self.assertEqual(parse_duration(" 1ms"), 1)
        self.assertEqual(parse_duration("1.5h "), 5400000)

    def test_other_whitespace_rejected(self):
        for text in ("\t1h", "1h\n", "1h\r\n", "\u00a01h", "1h\u3000",
                     "1h\u00a030m", "1h\t30m"):
            with self.subTest(repr(text)):
                with self.assertRaises(ValueError):
                    parse_duration(text)

    def test_internal_ascii_space_rejected(self):
        for text in ("1h 30m", "1 h"):
            with self.subTest(repr(text)):
                with self.assertRaises(ValueError):
                    parse_duration(text)


class ParseComponents(unittest.TestCase):
    """R3, R4: number immediately followed by unit; lowercase units only."""

    def test_malformed(self):
        for text in ("1", "h", "ms", "1.5", "1h30", "1h30m5", "soon",
                     "1h!!", "1h,30m"):
            with self.subTest(repr(text)):
                with self.assertRaises(ValueError):
                    parse_duration(text)

    def test_wrong_units(self):
        for text in ("1H", "1D", "1M", "1S", "1MS", "1mS", "1w", "1day",
                     "1hr", "1min", "1us", "1\u00b5s"):
            with self.subTest(repr(text)):
                with self.assertRaises(ValueError):
                    parse_duration(text)

    def test_ms_is_one_token(self):
        self.assertEqual(parse_duration("1ms"), 1)
        self.assertEqual(parse_duration("1h30ms"), 3600030)

    def test_unit_without_number(self):
        for text in ("1mss", "1hm", "1hms"):
            with self.subTest(repr(text)):
                with self.assertRaises(ValueError):
                    parse_duration(text)


class ParseOrder(unittest.TestCase):
    """R5: strictly descending unit rank, each unit once, skips allowed."""

    def test_valid(self):
        self.assertEqual(parse_duration("1h30m"), 5400000)
        self.assertEqual(parse_duration("1s1ms"), 1001)
        self.assertEqual(parse_duration("1m1s"), 61000)
        self.assertEqual(parse_duration("1d1h1m1s1ms"), 90061001)

    def test_invalid_order_or_repeat(self):
        for text in ("30m1h", "1m1m", "1h1h", "1ms1s", "1h1m1s1ms1h",
                     "1m0m", "0d1d"):
            with self.subTest(repr(text)):
                with self.assertRaises(ValueError):
                    parse_duration(text)

    def test_zero_counts_valid(self):
        self.assertEqual(parse_duration("0s"), 0)
        self.assertEqual(parse_duration("0d"), 0)
        self.assertEqual(parse_duration("0ms"), 0)
        self.assertEqual(parse_duration("0d0h0m0s0ms"), 0)
        self.assertEqual(parse_duration("1h0m"), 3600000)
        self.assertEqual(parse_duration("0d1h"), 3600000)
        self.assertEqual(parse_duration("1h0m1s"), 3601000)
        self.assertEqual(parse_duration("1h30m0s"), 5400000)

    def test_rank_order_not_magnitude(self):
        self.assertEqual(parse_duration("1d36h"), 216000000)


class ParseNumbers(unittest.TestCase):
    """R6: ASCII digits only; leading zeros allowed; no signs/exponents."""

    def test_leading_zeros(self):
        self.assertEqual(parse_duration("007s"), 7000)
        self.assertEqual(parse_duration("0001h"), 3600000)
        self.assertEqual(parse_duration("000.000s"), 0)
        self.assertEqual(parse_duration("00.5s"), 500)

    def test_invalid_number_shapes(self):
        for text in ("+1h", "-1h", "\u22121h", "1_0s", "1,000s", "1e3s",
                     "1E3s", "1e-3s", "0x10s", "1.2.3s", "1..5s", "--1s"):
            with self.subTest(repr(text)):
                with self.assertRaises(ValueError):
                    parse_duration(text)

    def test_non_ascii_digits_rejected(self):
        for text in ("\u0661h", "\uff11h", "\u096d h".replace(" ", ""),
                     "1h\u0662m", "\u00b2s", "\u00bds"):
            with self.subTest(repr(text)):
                with self.assertRaises(ValueError):
                    parse_duration(text)


class ParseFractions(unittest.TestCase):
    """R7, R9: fraction only on last component; whole ms required."""

    def test_valid_fractions(self):
        self.assertEqual(parse_duration("1.5h"), 5400000)
        self.assertEqual(parse_duration("0.25s"), 250)
        self.assertEqual(parse_duration("1.5d"), 129600000)
        self.assertEqual(parse_duration("1.5m"), 90000)
        self.assertEqual(parse_duration("1.5s"), 1500)
        self.assertEqual(parse_duration("1h1.5m"), 3690000)
        self.assertEqual(parse_duration("1h30m1.5s"), 5401500)
        self.assertEqual(parse_duration("1d1.5h"), 91800000)
        self.assertEqual(parse_duration("1.05s"), 1050)
        self.assertEqual(parse_duration("1.500s"), 1500)
        self.assertEqual(parse_duration("1.0ms"), 1)
        self.assertEqual(parse_duration("0.0ms"), 0)
        self.assertEqual(parse_duration("1.0000025h"), 3600009)
        self.assertEqual(parse_duration("0.00001d"), 864)
        self.assertEqual(parse_duration("0.0000003125d"), 27)

    def test_invalid_fraction_shapes(self):
        for text in (".5s", "1.s", "1.h"):
            with self.subTest(repr(text)):
                with self.assertRaises(ValueError):
                    parse_duration(text)

    def test_fraction_must_be_on_last_component(self):
        for text in ("1.5h30m", "1.5s1ms", "1.0h30m", "1.5h0m",
                     "1h30m1.5s0ms"):
            with self.subTest(repr(text)):
                with self.assertRaises(ValueError):
                    parse_duration(text)

    def test_non_whole_ms(self):
        for text in ("0.0005s", "0.5ms", "1.5ms", "0.1ms", "1.0005s",
                     "1.2345s", "0.0001s", "123.456ms", "0.000001d",
                     "0.000001h"):
            with self.subTest(repr(text)):
                with self.assertRaises(ValueError):
                    parse_duration(text)

    def test_long_fraction_float_traps(self):
        for text in ("1." + "0" * 21 + "1h",
                     "1." + "0" * 400 + "1s",
                     "0." + "0" * 400 + "1s",
                     "0." + "0" * 400 + "1ms"):
            with self.subTest(repr(text)):
                with self.assertRaises(ValueError):
                    parse_duration(text)


class ParseOversizeAndBig(unittest.TestCase):
    """R8: components may exceed next unit; exact big-int arithmetic."""

    def test_oversize(self):
        self.assertEqual(parse_duration("90m"), 5400000)
        self.assertEqual(parse_duration("36h"), 129600000)
        self.assertEqual(parse_duration("24h"), 86400000)
        self.assertEqual(parse_duration("60m"), 3600000)
        self.assertEqual(parse_duration("1000ms"), 1000)
        self.assertEqual(parse_duration("1s1000ms"), 2000)
        self.assertEqual(parse_duration("365d"), 31536000000)
        self.assertEqual(parse_duration("1000000d"), 86400000000000)

    def test_big_numbers_exact(self):
        self.assertEqual(parse_duration("9007199254740993ms"),
                         9007199254740993)
        self.assertEqual(parse_duration("1" + "0" * 30 + "ms"), 10 ** 30)
        self.assertEqual(parse_duration("9" * 400 + "ms"), int("9" * 400))
        self.assertEqual(parse_duration("1" + "0" * 100 + "d"),
                         86400000 * 10 ** 100)
        self.assertEqual(
            parse_duration("123456789012345678901234567890.123s"),
            123456789012345678901234567890123)
        self.assertEqual(parse_duration("1" + "0" * 30 + ".001s"),
                         10 ** 33 + 1)

    def test_returns_int(self):
        self.assertIsInstance(parse_duration("1h"), int)


class FormatTypeAndSign(unittest.TestCase):
    """R11: int (not bool) required, checked before sign; negative ValueError."""

    def test_type_errors(self):
        for bad in (True, False, 1.0, "1000", None, [1], -1.0):
            with self.subTest(repr(bad)):
                with self.assertRaises(TypeError):
                    format_duration(bad)

    def test_negative_value_error(self):
        for bad in (-1, -1000, -(2 ** 63)):
            with self.subTest(repr(bad)):
                with self.assertRaises(ValueError):
                    format_duration(bad)

    def test_negative_zero(self):
        self.assertEqual(format_duration(-0), "0s")


class FormatCanonical(unittest.TestCase):
    """R12: canonical d/h/m/s/ms form."""

    CASES = [
        (0, "0s"),
        (1, "1ms"),
        (999, "999ms"),
        (1000, "1s"),
        (1001, "1s1ms"),
        (1500, "1s500ms"),
        (59999, "59s999ms"),
        (60000, "1m"),
        (60001, "1m1ms"),
        (90000, "1m30s"),
        (3599999, "59m59s999ms"),
        (3600000, "1h"),
        (3600001, "1h1ms"),
        (86399999, "23h59m59s999ms"),
        (86400000, "1d"),
        (86400001, "1d1ms"),
        (90061001, "1d1h1m1s1ms"),
        (172890000, "2d1m30s"),
        (604800000, "7d"),
        (999999999, "11d13h46m39s999ms"),
        (10 ** 18, "11574074074d1h46m40s"),
        (2 ** 53 + 1, "104249991d8h59m993ms"),
        (10 ** 30, "11574074074074074074074d1h46m40s"),
        (10 ** 40,
         "115740740740740740740740740740740d17h46m40s"),
    ]

    def test_canonical(self):
        for ms, expected in self.CASES:
            with self.subTest(ms=ms):
                self.assertEqual(format_duration(ms), expected)


class Roundtrip(unittest.TestCase):
    """R13: parse(format(n)) == n."""

    def test_roundtrip(self):
        for n in list(range(0, 10000)) + [10 ** 18, 2 ** 53 + 1, 10 ** 30,
                                          10 ** 40, 999999999]:
            with self.subTest(n=n):
                self.assertEqual(parse_duration(format_duration(n)), n)


# --- Repair round: >4300-digit inputs and reviewer-coverage gaps -------------

_CHUNK = 1024  # must match the chunk size used inside duration.py


def _int_from_digits(digits):
    """Build an int chunk-wise so this test file never hits the int<->str cap."""
    num = 0
    for pos in range(0, len(digits), _CHUNK):
        chunk = digits[pos:pos + _CHUNK]
        num = num * 10 ** len(chunk) + int(chunk)
    return num


def _decimal_digits(value):
    """Ordinary decimal digit string of a positive int, built chunk-wise."""
    parts = []
    while value:
        value, rem = divmod(value, 10 ** _CHUNK)
        parts.append(str(rem).zfill(_CHUNK))
    return "".join(reversed(parts)).lstrip("0")


class BigDigitRuns(unittest.TestCase):
    """R8/R12/R13 with digit counts above CPython's 4300 int<->str cap."""

    def test_parse_5000_nines_ms(self):
        self.assertEqual(parse_duration("9" * 5000 + "ms"),
                         _int_from_digits("9" * 5000))

    def test_parse_5000_zeros_ms(self):
        self.assertEqual(parse_duration("1" + "0" * 5000 + "ms"), 10 ** 5000)

    def test_format_10_pow_4400(self):
        s = format_duration(10 ** 4400)
        self.assertIsInstance(s, str)
        days, rem = divmod(10 ** 4400, 86400000)
        # Canonical suffix for rem, computed independently of format_duration.
        suffix = ""
        for unit, size in (("h", 3600000), ("m", 60000), ("s", 1000),
                           ("ms", 1)):
            value, rem = divmod(rem, size)
            if value:
                suffix += str(value) + unit
        self.assertEqual(s, _decimal_digits(days) + "d" + suffix)
        self.assertTrue(suffix)

    def test_roundtrip_over_4300_digits(self):
        n = 10 ** 5000 + 12345
        self.assertEqual(parse_duration(format_duration(n)), n)


class PinnedBehaviour(unittest.TestCase):
    """Reviewer-coverage gaps: cases already correct, pinned as tests."""

    def test_exact_ms_boundary(self):
        self.assertEqual(parse_duration("0.001s"), 1)

    def test_roundtrip_boundary_neighbours(self):
        for n in (999, 1000, 1001, 59999, 60000, 60001, 3599999, 3600000,
                  3600001, 86399999, 86400000, 86400001, 172890000,
                  604800000):
            with self.subTest(n=n):
                self.assertEqual(parse_duration(format_duration(n)), n)

    def test_fraction_day_valid_mirror(self):
        self.assertEqual(parse_duration("0.0001d"), 8640)

    def test_leading_zeros_with_fraction(self):
        self.assertEqual(parse_duration("007.5s"), 7500)

    def test_oversize_then_component(self):
        self.assertEqual(parse_duration("1h90m"), 9000000)

    def test_more_whitespace_and_lookalikes(self):
        for text in ("\x0b1h", "1h\x0c", "1h\u2028", "\u16801h",
                     "\u20071h", "1h\u200b30m", "\ufeff1h"):
            with self.subTest(repr(text)):
                with self.assertRaises(ValueError):
                    parse_duration(text)

    def test_int_subclass_accepted(self):
        import enum

        class N(enum.IntEnum):
            X = 90000

        self.assertEqual(format_duration(N.X), "1m30s")


if __name__ == "__main__":
    unittest.main()
