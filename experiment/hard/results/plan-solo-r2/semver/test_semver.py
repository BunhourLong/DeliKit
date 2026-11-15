"""Tests for npm-style version ranges in semver.py."""

import unittest

from semver import compare, satisfies


class BasicRanges(unittest.TestCase):
    def test_caret(self):
        self.assertTrue(satisfies("1.4.0", "^1.2.3"))
        self.assertFalse(satisfies("2.0.0", "^1.2.3"))
        self.assertTrue(satisfies("1.2.3", "^1.2.3"))
        self.assertFalse(satisfies("1.2.2", "^1.2.3"))

    def test_caret_below_one(self):
        self.assertTrue(satisfies("0.2.9", "^0.2.3"))
        self.assertFalse(satisfies("0.3.0", "^0.2.3"))
        self.assertTrue(satisfies("0.0.3", "^0.0.3"))
        self.assertFalse(satisfies("0.0.4", "^0.0.3"))

    def test_caret_with_x(self):
        self.assertTrue(satisfies("1.9.0", "^1.x"))
        self.assertFalse(satisfies("2.0.0", "^1.x"))
        self.assertTrue(satisfies("0.5.0", "^0.x"))
        self.assertFalse(satisfies("1.0.0", "^0.x"))
        self.assertTrue(satisfies("0.0.9", "^0.0.x"))
        self.assertFalse(satisfies("0.1.0", "^0.0.x"))
        self.assertTrue(satisfies("1.5.0", "^1"))
        self.assertTrue(satisfies("1.5.0", "^1.x.3"))

    def test_tilde(self):
        self.assertTrue(satisfies("1.2.9", "~1.2.3"))
        self.assertFalse(satisfies("1.3.0", "~1.2.3"))
        self.assertTrue(satisfies("1.2.0", "~1.2"))
        self.assertFalse(satisfies("1.3.0", "~1.2"))
        self.assertTrue(satisfies("1.9.0", "~1"))
        self.assertFalse(satisfies("2.0.0", "~1"))
        self.assertTrue(satisfies("0.2.5", "~0.2.3"))
        self.assertFalse(satisfies("0.3.0", "~0.2.3"))

    def test_comparator_set(self):
        self.assertTrue(satisfies("1.5.0", ">=1.2.3 <2.0.0"))
        self.assertFalse(satisfies("2.0.0", ">=1.2.3 <2.0.0"))
        self.assertFalse(satisfies("1.2.2", ">=1.2.3 <2.0.0"))

    def test_operators_with_whitespace(self):
        self.assertTrue(satisfies("1.5.0", ">= 1.2.3 < 2.0.0"))
        self.assertTrue(satisfies("1.5.0", "1.5.0 >= 1.2.3"))

    def test_plain_and_equals(self):
        self.assertTrue(satisfies("1.2.3", "1.2.3"))
        self.assertTrue(satisfies("1.2.3", "=1.2.3"))
        self.assertFalse(satisfies("1.2.4", "=1.2.3"))
        self.assertTrue(satisfies("v1.2.3", "1.2.3"))
        self.assertTrue(satisfies("1.2.3+build.5", "1.2.3"))

    def test_gt_and_lt(self):
        self.assertTrue(satisfies("1.2.4", ">1.2.3"))
        self.assertFalse(satisfies("1.2.3", ">1.2.3"))
        self.assertTrue(satisfies("1.2.2", "<1.2.3"))
        self.assertFalse(satisfies("1.2.3", "<1.2.3"))

    def test_gtlt_with_partial_versions(self):
        # >1.2 means every version in 1.2.x is out.
        self.assertTrue(satisfies("1.3.0", ">1.2"))
        self.assertFalse(satisfies("1.2.9", ">1.2"))
        self.assertFalse(satisfies("1.3.0-beta", ">1.2"))
        self.assertTrue(satisfies("2.0.0", ">1"))
        self.assertFalse(satisfies("1.9.9", ">1"))
        # <=1.2 allows 1.2.9 but not 1.3.0.
        self.assertTrue(satisfies("1.2.9", "<=1.2"))
        self.assertFalse(satisfies("1.3.0", "<=1.2"))
        self.assertTrue(satisfies("1.9.9", "<=1"))
        self.assertFalse(satisfies("2.0.0", "<=1"))
        self.assertFalse(satisfies("1.1.0", ">1.2"))
        self.assertTrue(satisfies("1.1.0", "<1.2"))
        self.assertTrue(satisfies("1.2.0", ">=1.2"))
        self.assertFalse(satisfies("1.1.9", ">=1.2"))

    def test_x_ranges(self):
        self.assertTrue(satisfies("1.2.3", "1.2.x"))
        self.assertFalse(satisfies("1.3.0", "1.2.x"))
        self.assertTrue(satisfies("1.9.9", "1.x"))
        self.assertFalse(satisfies("2.0.0", "1.x"))
        self.assertTrue(satisfies("1.2.3", "1.2"))
        self.assertFalse(satisfies("1.3.0", "1.2"))
        self.assertTrue(satisfies("1.9.9", "1"))
        self.assertTrue(satisfies("1.2.3", "*"))
        self.assertTrue(satisfies("1.2.3", ""))
        self.assertTrue(satisfies("1.2.3", "x"))
        self.assertTrue(satisfies("1.2.3", "X"))
        self.assertTrue(satisfies("1.2.3", ">=0.0.0"))
        self.assertFalse(satisfies("2.0.0", "1.2.x"))

    def test_gtlt_with_x_wildcards(self):
        self.assertFalse(satisfies("1.0.0", ">*"))
        self.assertTrue(satisfies("1.5.0", "^1.x.3"))
        self.assertFalse(satisfies("2.0.0", "^1.x.3"))

    def test_hyphen_ranges(self):
        self.assertTrue(satisfies("1.2.4", "1.2.3 - 2.3.4"))
        self.assertTrue(satisfies("2.3.4", "1.2.3 - 2.3.4"))
        self.assertFalse(satisfies("2.3.5", "1.2.3 - 2.3.4"))
        self.assertFalse(satisfies("1.2.2", "1.2.3 - 2.3.4"))

    def test_hyphen_ranges_with_partial_versions(self):
        self.assertTrue(satisfies("2.3.9", "1.2.3 - 2.3"))
        self.assertFalse(satisfies("2.4.0", "1.2.3 - 2.3"))
        self.assertTrue(satisfies("2.9.9", "1.2.3 - 2"))
        self.assertFalse(satisfies("3.0.0", "1.2.3 - 2"))
        self.assertTrue(satisfies("1.2.0", "1.2 - 2.3.4"))
        self.assertFalse(satisfies("1.1.9", "1.2 - 2.3.4"))

    def test_hyphen_ranges_with_prerelease(self):
        self.assertTrue(satisfies("1.2.3-beta", "1.2.3-beta - 2.0.0"))
        self.assertFalse(satisfies("2.0.0-beta", "1.2.3-beta - 2.0.0"))

    def test_or_of_alternatives(self):
        self.assertTrue(satisfies("2.0.0", "^1.0.0 || ^2.0.0"))
        self.assertTrue(satisfies("1.5.0", "^1.0.0 || ^2.0.0"))
        self.assertFalse(satisfies("2.5.0", "^1.0.0 || ^3.0.0"))

    def test_any_invalid_alternative_invalidates_the_range(self):
        self.assertFalse(satisfies("1.2.3", "1.2.3 || bogus"))
        self.assertFalse(satisfies("1.2.3", "1.2.3 | 2.0.0"))
        self.assertFalse(satisfies("1.2.3", "1.2.3 >*"))

    def test_null_set_poisons_its_alternative(self):
        self.assertFalse(satisfies("1.2.3", "1.2.3 >*"))
        self.assertFalse(satisfies("1.2.3", ">*"))


class PrereleaseBehaviour(unittest.TestCase):
    def test_prerelease_never_satisfies_plain_ranges(self):
        self.assertFalse(satisfies("1.2.3-beta", "*"))
        self.assertFalse(satisfies("1.2.3-beta", ""))
        self.assertFalse(satisfies("1.2.3-beta", "^1.0.0"))
        self.assertFalse(satisfies("1.2.3-beta", "1.2.x"))
        self.assertFalse(satisfies("1.2.3-beta", ">=0.0.0"))

    def test_prerelease_allowed_for_same_tuple_with_prerelease(self):
        self.assertTrue(satisfies("1.2.3-beta", "^1.2.3-beta"))
        self.assertTrue(satisfies("1.2.3-beta.2", "~1.2.3-beta.2"))
        self.assertTrue(satisfies("1.2.3-beta.4", "~1.2.3-beta.2"))
        self.assertFalse(satisfies("1.2.3-alpha", "~1.2.3-beta"))
        self.assertTrue(satisfies("1.2.4", "~1.2.3-beta"))

    def test_prerelease_of_other_tuples_is_excluded(self):
        self.assertFalse(satisfies("1.2.4-beta", "~1.2.3-beta.2"))
        self.assertFalse(satisfies("1.3.0-beta", "^1.2.3-beta"))
        self.assertFalse(satisfies("2.0.0-beta", "^1.2.3-beta"))
        self.assertFalse(satisfies("1.2.9-beta", "~1.2.3"))

    def test_prerelease_comparators(self):
        self.assertTrue(satisfies("1.2.3-beta", ">=1.2.3-alpha"))
        self.assertFalse(satisfies("1.2.3-alpha", ">=1.2.3-beta"))
        self.assertFalse(satisfies("1.2.4-beta", ">1.2"))
        self.assertFalse(satisfies("1.2.4-beta", "<=1.2"))


class InvalidInputs(unittest.TestCase):
    def test_invalid_versions(self):
        self.assertFalse(satisfies("1.2", "1.2.3"))
        self.assertFalse(satisfies("1", "1.2.3"))
        self.assertFalse(satisfies("abc", "1.2.3"))
        self.assertFalse(satisfies("1.2.3.4", "1.2.3"))
        self.assertFalse(satisfies("01.2.3", "1.2.3"))
        self.assertFalse(satisfies("1.02.3", "1.2.3"))
        self.assertFalse(satisfies("1.2.3-01", "1.2.3"))
        self.assertFalse(satisfies("1.2.3-", "1.2.3"))
        self.assertFalse(satisfies("=1.2.3", "1.2.3"))
        self.assertFalse(satisfies("", "1.2.3"))

    def test_invalid_ranges(self):
        self.assertFalse(satisfies("1.2.3", "bogus"))
        self.assertFalse(satisfies("1.2.3", "1.x.3"))
        self.assertFalse(satisfies("1.2.3", ">1.2.3.4"))
        self.assertFalse(satisfies("1.2.3", ">= 1.2.3 - 2.0.0"))
        self.assertFalse(satisfies("1.2.3", "1.2.3 - 2.3-beta"))
        self.assertFalse(satisfies("1.2.3", "not a range at all"))

    def test_long_version_is_invalid(self):
        self.assertFalse(satisfies("1.2.3" + "0" * 256, "1.2.3"))

    def test_whitespace_around_version(self):
        self.assertTrue(satisfies(" 1.2.3 ", "1.2.3"))
        self.assertFalse(satisfies("1.2 .3", "1.2.3"))


class Compare(unittest.TestCase):
    def test_main_versions(self):
        self.assertEqual(compare("1.2.3", "1.10.0"), -1)
        self.assertEqual(compare("1.0.0", "1.0.0"), 0)
        self.assertEqual(compare("2.0.0", "1.9.9"), 1)
        self.assertEqual(compare("1.2.3", "1.2.4"), -1)

    def test_v_prefix_and_whitespace(self):
        self.assertEqual(compare("1.2.3", "v1.2.3"), 0)
        self.assertEqual(compare(" 1.2.3 ", "1.2.3"), 0)

    def test_build_metadata_ignored(self):
        self.assertEqual(compare("1.2.3+build.1", "1.2.3"), 0)
        self.assertEqual(compare("1.2.3+a.1", "1.2.3+b.2"), 0)

    def test_no_prerelease_ranks_higher(self):
        self.assertEqual(compare("1.0.0", "1.0.0-rc.1"), 1)
        self.assertEqual(compare("1.0.0-rc.1", "1.0.0"), -1)

    def test_prerelease_identifiers(self):
        self.assertEqual(compare("1.0.0-alpha", "1.0.0-beta"), -1)
        self.assertEqual(compare("1.0.0-alpha", "1.0.0-alpha.1"), -1)
        self.assertEqual(compare("1.0.0-alpha.1", "1.0.0-alpha.beta"), -1)
        self.assertEqual(compare("1.0.0-beta", "1.0.0-alpha.10"), 1)
        self.assertEqual(compare("1.0.0-alpha.2", "1.0.0-alpha.10"), -1)
        self.assertEqual(compare("1.0.0-2", "1.0.0-10"), -1)
        self.assertEqual(compare("1.0.0-Alpha", "1.0.0-alpha"), -1)

    def test_invalid_versions_raise(self):
        with self.assertRaises(ValueError):
            compare("1.2", "1.2.3")
        with self.assertRaises(ValueError):
            compare("1.2.3", "not-a-version")
        with self.assertRaises(ValueError):
            compare("01.2.3", "1.2.3")


if __name__ == "__main__":
    unittest.main()
