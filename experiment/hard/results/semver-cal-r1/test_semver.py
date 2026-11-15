"""Behaviour tests for semver.satisfies / semver.compare.

Expectations mirror node-semver (https://github.com/npm/node-semver) with
its default options, covering x-ranges, tildes, carets, hyphen ranges,
comparator sets, `||` alternatives, invalid inputs and the rule that a
prerelease version only satisfies a range that explicitly names a
prerelease of the same [major, minor, patch] tuple.
"""

import unittest

from semver import compare, satisfies


class SatisfiesBasics(unittest.TestCase):
    def test_exact(self):
        self.assertTrue(satisfies("1.2.3", "1.2.3"))
        self.assertFalse(satisfies("1.2.4", "1.2.3"))
        self.assertTrue(satisfies("1.2.3", "=1.2.3"))
        self.assertTrue(satisfies("1.2.3", "=v1.2.3"))

    def test_operators(self):
        self.assertTrue(satisfies("1.2.3", ">=1.2.3"))
        self.assertFalse(satisfies("1.2.2", ">=1.2.3"))
        self.assertTrue(satisfies("1.2.2", "<=1.2.3"))
        self.assertTrue(satisfies("1.2.3", "<=1.2.3"))
        self.assertFalse(satisfies("1.2.4", "<=1.2.3"))
        self.assertTrue(satisfies("1.2.4", ">1.2.3"))
        self.assertFalse(satisfies("1.2.3", ">1.2.3"))
        self.assertTrue(satisfies("1.2.2", "<1.2.3"))
        self.assertFalse(satisfies("1.2.3", "<1.2.3"))

    def test_comparator_sets(self):
        self.assertTrue(satisfies("1.5.0", ">=1.2.3 <2.0.0"))
        self.assertFalse(satisfies("2.0.0", ">=1.2.3 <2.0.0"))
        self.assertFalse(satisfies("1.2.2", ">=1.2.3 <2.0.0"))
        self.assertTrue(satisfies("1.2.3", ">=1.2.3 <=2.0.0"))
        self.assertTrue(satisfies("2.0.0", ">=1.2.3 <=2.0.0"))
        self.assertFalse(satisfies("2.0.1", ">=1.2.3 <=2.0.0"))
        self.assertTrue(satisfies("0.5.0", ">0.0.0 <1.0.0"))
        self.assertFalse(satisfies("1.0.0", ">0.0.0 <1.0.0"))

    def test_or_sets(self):
        self.assertTrue(satisfies("1.2.3", "1.2.3 || >=2.0.0"))
        self.assertTrue(satisfies("2.5.0", "1.2.3 || >=2.0.0"))
        self.assertTrue(satisfies("2.0.0", "1.2.3 || >=2.0.0"))
        self.assertFalse(satisfies("1.5.0", "1.2.3 || >=2.0.0"))
        self.assertTrue(satisfies("1.2.3", "^1.2.0 || ^2.0.0"))
        self.assertTrue(satisfies("2.5.0", "^1.2.0 || ^2.0.0"))
        self.assertFalse(satisfies("3.0.0", "^1.2.0 || ^2.0.0"))
        self.assertTrue(satisfies("1.0.0", "*||^2.0.0"))
        self.assertTrue(satisfies("1.0.0", "^1.0.0||"))

    def test_whitespace_forms(self):
        self.assertTrue(satisfies("1.2.3", ">= 1.2.3 < 2.0.0"))
        self.assertTrue(satisfies("1.2.3", ">=  1.2.3   <2.0.0"))
        self.assertTrue(satisfies("1.2.3", "= 1.2.3"))
        self.assertTrue(satisfies("1.2.3", "~ 1.2.3"))
        self.assertTrue(satisfies("1.2.3", "^ 1.2.3"))
        # a comparator jammed against the next one is a single invalid token
        self.assertFalse(satisfies("1.2.3", ">=1.2.3<2.0.0"))
        self.assertTrue(satisfies("1.0.0", "   "))


class SatisfiesCaret(unittest.TestCase):
    def test_full_version(self):
        self.assertTrue(satisfies("1.2.3", "^1.2.3"))
        self.assertTrue(satisfies("1.9.9", "^1.2.3"))
        self.assertFalse(satisfies("1.2.2", "^1.2.3"))
        self.assertFalse(satisfies("2.0.0", "^1.2.3"))
        self.assertTrue(satisfies("0.2.3", "^0.2.3"))
        self.assertTrue(satisfies("0.2.4", "^0.2.3"))
        self.assertFalse(satisfies("0.3.0", "^0.2.3"))
        self.assertTrue(satisfies("0.0.3", "^0.0.3"))
        self.assertFalse(satisfies("0.0.4", "^0.0.3"))

    def test_partial_version(self):
        self.assertTrue(satisfies("1.2.9", "^1.2"))
        self.assertTrue(satisfies("1.3.0", "^1.2"))
        self.assertTrue(satisfies("0.2.9", "^0.2"))
        self.assertFalse(satisfies("0.3.0", "^0.2"))
        self.assertTrue(satisfies("0.0.9", "^0.0"))
        self.assertFalse(satisfies("0.1.0", "^0.0"))
        self.assertTrue(satisfies("1.9.9", "^1"))
        self.assertFalse(satisfies("2.0.0", "^1"))
        self.assertTrue(satisfies("0.9.9", "^0"))
        self.assertFalse(satisfies("1.0.0", "^0"))

    def test_x_versions(self):
        self.assertTrue(satisfies("1.5.0", "^1.x"))
        self.assertTrue(satisfies("0.0.5", "^0.0.x"))
        self.assertFalse(satisfies("0.1.0", "^0.0.x"))
        self.assertTrue(satisfies("0.0.0", "^0.0.0"))
        self.assertFalse(satisfies("0.0.1", "^0.0.0"))
        self.assertFalse(satisfies("1.2.3", "^0.0.0"))


class SatisfiesTilde(unittest.TestCase):
    def test_full_version(self):
        self.assertTrue(satisfies("1.2.3", "~1.2.3"))
        self.assertTrue(satisfies("1.2.9", "~1.2.3"))
        self.assertFalse(satisfies("1.2.2", "~1.2.3"))
        self.assertFalse(satisfies("1.3.0", "~1.2.3"))
        self.assertTrue(satisfies("0.2.3", "~0.2.3"))
        self.assertTrue(satisfies("0.2.9", "~0.2.3"))
        self.assertFalse(satisfies("0.3.0", "~0.2.3"))

    def test_partial_version(self):
        self.assertTrue(satisfies("1.2.0", "~1.2"))
        self.assertTrue(satisfies("1.2.9", "~1.2"))
        self.assertFalse(satisfies("1.1.9", "~1.2"))
        self.assertFalse(satisfies("1.3.0", "~1.2"))
        self.assertTrue(satisfies("1.9.9", "~1"))
        self.assertTrue(satisfies("1.0.0", "~1"))
        self.assertFalse(satisfies("2.0.0", "~1"))

    def test_x_versions(self):
        self.assertTrue(satisfies("1.2.5", "~1.2.x"))
        self.assertFalse(satisfies("1.3.0", "~1.2.x"))
        self.assertTrue(satisfies("1.2.3", "~>1.2.3"))
        self.assertTrue(satisfies("9.9.9", "~x"))


class SatisfiesXRanges(unittest.TestCase):
    def test_wildcards(self):
        self.assertTrue(satisfies("1.2.3", "*"))
        self.assertTrue(satisfies("1.2.3", ""))
        self.assertTrue(satisfies("1.2.3", "x"))
        self.assertTrue(satisfies("1.2.3", "X"))
        self.assertTrue(satisfies("1.2.3", "1.x.x"))
        self.assertTrue(satisfies("1.2.3", "1.X"))
        self.assertTrue(satisfies("1.2.3", "1.*"))
        self.assertTrue(satisfies("9.9.9", "*"))

    def test_major_minor_wildcards(self):
        self.assertTrue(satisfies("1.2.3", "1.2.x"))
        self.assertTrue(satisfies("1.2.3", "1.2.*"))
        self.assertFalse(satisfies("1.3.0", "1.2.x"))
        self.assertTrue(satisfies("1.9.9", "1.x"))
        self.assertFalse(satisfies("2.0.0", "1.x"))
        self.assertTrue(satisfies("0.0.9", "0.x"))
        self.assertTrue(satisfies("0.0.3", "0.0.x"))
        self.assertFalse(satisfies("0.1.0", "0.0.x"))

    def test_partial_versions(self):
        self.assertTrue(satisfies("1.2.3", "1.2"))
        self.assertFalse(satisfies("1.3.0", "1.2"))
        self.assertFalse(satisfies("1.1.9", "1.2"))
        self.assertTrue(satisfies("1.2.3", "1"))
        self.assertFalse(satisfies("2.0.0", "1"))
        self.assertTrue(satisfies("0.9.9", "0"))
        self.assertFalse(satisfies("1.0.0", "0"))

    def test_operators_with_partials(self):
        self.assertTrue(satisfies("2.0.0", ">1"))
        self.assertFalse(satisfies("1.9.9", ">1"))
        self.assertTrue(satisfies("0.9.9", "<1"))
        self.assertFalse(satisfies("1.0.0", "<1"))
        self.assertTrue(satisfies("1.0.0", ">=1"))
        self.assertFalse(satisfies("0.9.9", ">=1"))
        self.assertTrue(satisfies("1.9.9", "<=1"))
        self.assertFalse(satisfies("2.0.0", "<=1"))
        self.assertTrue(satisfies("1.3.0", ">1.2"))
        self.assertFalse(satisfies("1.2.9", ">1.2"))
        self.assertFalse(satisfies("1.2.3", ">1.2"))
        self.assertTrue(satisfies("1.1.9", "<1.2"))
        self.assertFalse(satisfies("1.2.0", "<1.2"))
        self.assertTrue(satisfies("1.2.0", ">=1.2"))
        self.assertFalse(satisfies("1.1.9", ">=1.2"))
        self.assertTrue(satisfies("1.2.9", "<=1.2"))
        self.assertFalse(satisfies("1.3.0", "<=1.2"))
        self.assertTrue(satisfies("1.0.0", ">=1.x"))
        self.assertFalse(satisfies("0.9.9", ">=1.x"))
        self.assertTrue(satisfies("2.0.0", ">1.x"))
        self.assertFalse(satisfies("1.9.9", ">1.x"))

    def test_wildcards_with_operators(self):
        self.assertTrue(satisfies("1.0.0", ">=x"))
        self.assertTrue(satisfies("1.0.0", ">=*"))
        self.assertTrue(satisfies("1.0.0", "<=*"))
        self.assertTrue(satisfies("1.0.0", "=*"))
        self.assertFalse(satisfies("1.0.0", ">*"))
        self.assertFalse(satisfies("0.0.1", "<x"))
        self.assertTrue(satisfies("1.0.0", ">=0.0.0"))
        self.assertFalse(satisfies("1.0.0-beta", ">=0.0.0"))


class SatisfiesHyphen(unittest.TestCase):
    def test_full_bounds(self):
        self.assertTrue(satisfies("1.2.3", "1.2.3 - 2.3.4"))
        self.assertTrue(satisfies("2.3.4", "1.2.3 - 2.3.4"))
        self.assertFalse(satisfies("1.2.2", "1.2.3 - 2.3.4"))
        self.assertFalse(satisfies("2.3.5", "1.2.3 - 2.3.4"))

    def test_partial_bounds(self):
        self.assertTrue(satisfies("2.3.9", "1.2.3 - 2.3"))
        self.assertFalse(satisfies("2.4.0", "1.2.3 - 2.3"))
        self.assertTrue(satisfies("2.9.9", "1.2.3 - 2"))
        self.assertFalse(satisfies("3.0.0", "1.2.3 - 2"))
        self.assertTrue(satisfies("1.2.0", "1.2 - 2.3.4"))
        self.assertFalse(satisfies("1.1.9", "1.2 - 2.3.4"))
        self.assertTrue(satisfies("2.3.4", "1.2 - 2.3.4"))
        self.assertTrue(satisfies("1.0.0", "1 - 2.3.4"))
        self.assertTrue(satisfies("2.3.4", "1 - 2.3.4"))
        self.assertFalse(satisfies("2.3.5", "1 - 2.3.4"))

    def test_wildcard_bounds(self):
        self.assertTrue(satisfies("1.0.0", "* - 2.0.0"))
        self.assertTrue(satisfies("2.0.0", "* - 2.0.0"))
        self.assertFalse(satisfies("2.0.1", "* - 2.0.0"))
        self.assertTrue(satisfies("1.2.3", "1.2.3 - *"))
        self.assertTrue(satisfies("9.9.9", "1.2.3 - *"))
        self.assertTrue(satisfies("1.5.0", "1.x - 2"))
        self.assertFalse(satisfies("3.0.0", "1.x - 2"))

    def test_prerelease_bounds(self):
        self.assertTrue(satisfies("1.2.3-beta", "1.2.3-beta - 2.0.0"))
        self.assertTrue(satisfies("1.2.3-beta.4", "1.2.3-beta - 2.0.0"))
        self.assertFalse(satisfies("1.2.2-beta", "1.2.3-beta - 2.0.0"))
        self.assertFalse(satisfies("2.0.0-beta", "1.2.3-beta - 2.0.0"))
        self.assertTrue(satisfies("2.0.0-beta", "1.2.3 - 2.0.0-beta"))
        self.assertTrue(satisfies("2.0.0-alpha", "1.2.3 - 2.0.0-beta"))
        self.assertFalse(satisfies("2.1.0", "1.2.3 - 2.0.0-beta"))


class SatisfiesPrereleaseGating(unittest.TestCase):
    """A prerelease only matches when the range names that same tuple."""

    def test_named_prerelease(self):
        self.assertTrue(satisfies("1.2.3-beta", "^1.2.3-beta"))
        self.assertTrue(satisfies("1.2.3-beta", "~1.2.3-beta"))
        self.assertTrue(satisfies("1.2.3-beta", ">=1.2.3-beta <2.0.0"))
        self.assertTrue(satisfies("1.2.3-beta.2", "^1.2.3-beta.2"))
        self.assertTrue(satisfies("1.2.3-beta.4", "^1.2.3-beta"))
        self.assertTrue(satisfies("1.2.3-0", "^1.2.3-0"))
        self.assertTrue(satisfies("1.0.0-rc.1", ">=1.0.0-rc.0"))
        self.assertTrue(satisfies("1.2.3-beta", "1.2.3-alpha - 2.0.0"))

    def test_unnamed_prerelease(self):
        self.assertFalse(satisfies("1.2.3-beta", "^1.2.3"))
        self.assertFalse(satisfies("1.2.3-beta", "~1.2.3"))
        self.assertFalse(satisfies("1.2.3-beta", "1.2.3"))
        self.assertFalse(satisfies("1.2.3-beta", ">=1.2.3"))
        self.assertFalse(satisfies("1.2.3-beta", "<2.0.0"))
        self.assertFalse(satisfies("1.2.3-beta", "*"))
        self.assertFalse(satisfies("1.2.3-beta", ""))
        self.assertFalse(satisfies("1.2.3-beta", ">=0.0.0"))
        self.assertFalse(satisfies("1.2.3-beta", "1.2.3 - 2.0.0"))

    def test_other_tuple_prerelease(self):
        self.assertFalse(satisfies("1.2.4-alpha", ">=1.2.3-beta <2.0.0"))
        self.assertFalse(satisfies("2.0.0-beta", ">=1.2.3-beta <2.0.0"))
        self.assertFalse(satisfies("1.2.4-beta", "^1.2.3-beta"))
        self.assertFalse(satisfies("1.3.0-beta", "~1.2.3-beta"))
        self.assertFalse(satisfies("1.0.0-beta", ">=0.0.0-0"))
        self.assertFalse(satisfies("1.2.3-beta", ">=1.2.0-0 <2.0.0-0"))

    def test_low_prerelease(self):
        self.assertTrue(satisfies("1.0.0-alpha", "<1.0.0-beta"))
        self.assertFalse(satisfies("1.2.3-beta.1", "~1.2.3-beta.2"))
        self.assertFalse(satisfies("1.2.3-beta", ">=1.2.3-beta.2 <2.0.0"))


class SatisfiesInvalid(unittest.TestCase):
    def test_invalid_versions(self):
        for version in (
            "not-a-version",
            "1.2",
            "1",
            "1.2.3.4",
            "1.02.3",
            "01.2.3",
            "1.2.3-01",
            "1.2.3-alpha.01",
            "1.2.3-alpha..1",
            "1.2.3-alpha_1",
            "1.2.3+",
            "1.2.3-",
            "",
        ):
            self.assertFalse(satisfies(version, "^1.0.0"), version)

    def test_invalid_ranges(self):
        for rng in (
            "lol",
            ">=1.2.3 <",
            ">=",
            "1.0.0 -",
            ">=1.0.0,",
            "x.2.3",
            "1.x.3",
            ">=01.2.0",
            ">=1.2.3 <2.0.0 || not-a-range",
            ">=1.2.3 | <2.0.0",
            ">=1.2.3-beta.01",
        ):
            self.assertFalse(satisfies("1.0.0", rng), rng)

    def test_valid_but_unusual(self):
        self.assertTrue(satisfies("v1.2.3", "^1.0.0"))
        self.assertTrue(satisfies(" 1.2.3 ", "^1.0.0"))
        self.assertTrue(satisfies("1.2.3+build.5", "^1.2.0"))
        self.assertTrue(satisfies("1.2.0+build", "<1.2.1"))
        self.assertTrue(satisfies("1.2.3-alpha.0a", ">=1.2.3-alpha.0a"))
        self.assertFalse(satisfies("1.2.3" + "0" * 300, "^1.0.0"))
        self.assertTrue(satisfies("1.0.0", "||"))
        self.assertFalse(satisfies("1.0.0-beta", "||"))


class CompareTests(unittest.TestCase):
    def test_numeric_ordering(self):
        self.assertEqual(compare("1.2.3", "1.2.3"), 0)
        self.assertEqual(compare("1.2.3", "1.2.4"), -1)
        self.assertEqual(compare("1.2.4", "1.2.3"), 1)
        self.assertEqual(compare("1.2.3", "1.10.0"), -1)
        self.assertEqual(compare("1.2.3", "1.2.10"), -1)
        self.assertEqual(compare("10.0.0", "9.0.0"), 1)
        self.assertEqual(compare("2.0.0", "10.0.0"), -1)
        self.assertEqual(compare("0.0.0", "0.0.0"), 0)

    def test_prerelease_ordering(self):
        self.assertEqual(compare("1.2.3-alpha", "1.2.3"), -1)
        self.assertEqual(compare("1.2.3", "1.2.3-alpha"), 1)
        self.assertEqual(compare("1.0.0-alpha", "1.0.0-beta"), -1)
        self.assertEqual(compare("1.0.0-beta", "1.0.0-alpha"), 1)
        self.assertEqual(compare("1.0.0-alpha", "1.0.0-alpha.1"), -1)
        self.assertEqual(compare("1.0.0-alpha.1", "1.0.0-alpha"), 1)
        self.assertEqual(compare("1.0.0-alpha.1", "1.0.0-alpha.beta"), -1)
        self.assertEqual(compare("1.0.0-alpha.beta", "1.0.0-alpha.1"), 1)
        self.assertEqual(compare("1.0.0-1", "1.0.0-alpha"), -1)
        self.assertEqual(compare("1.0.0-alpha.0a", "1.0.0-alpha.0b"), -1)
        self.assertEqual(compare("1.0.0-0", "1.0.0-1"), -1)
        self.assertEqual(compare("1.0.0-2", "1.0.0-10"), -1)

    def test_build_metadata_ignored(self):
        self.assertEqual(compare("1.0.0+build.1", "1.0.0"), 0)
        self.assertEqual(compare("1.0.0+a", "1.0.0+b"), 0)
        self.assertEqual(compare("1.0.0-rc.1+build", "1.0.0-rc.1"), 0)
        self.assertEqual(compare("1.0.0", "1.0.0+build.1"), 0)

    def test_v_prefix(self):
        self.assertEqual(compare("v1.2.3", "1.2.3"), 0)
        self.assertEqual(compare("v1.2.3", "v1.2.4"), -1)

    def test_invalid_raises_value_error(self):
        for pair in (("1.0", "1.0.0"), ("1.0.0", "foo"), ("", "1.0.0"),
                     ("1.0.0", "1.0.0.0"), ("1.0.0", "1.02.0")):
            with self.assertRaises(ValueError):
                compare(*pair)


if __name__ == "__main__":
    unittest.main()
