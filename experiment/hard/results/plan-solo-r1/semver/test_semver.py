import unittest

from semver import compare, satisfies


def T(version, rng):
    return satisfies(version, rng)


class PublicTests(unittest.TestCase):
    def test_caret(self):
        self.assertTrue(satisfies("1.4.0", "^1.2.3"))
        self.assertFalse(satisfies("2.0.0", "^1.2.3"))

    def test_comparator_set(self):
        self.assertTrue(satisfies("1.5.0", ">=1.2.3 <2.0.0"))

    def test_compare(self):
        self.assertEqual(compare("1.2.3", "1.10.0"), -1)
        self.assertEqual(compare("1.0.0", "1.0.0"), 0)


class ExactTests(unittest.TestCase):
    def test_exact(self):
        self.assertTrue(satisfies("1.2.3", "1.2.3"))
        self.assertFalse(satisfies("1.2.4", "1.2.3"))

    def test_equals_sign(self):
        self.assertTrue(satisfies("1.2.3", "=1.2.3"))

    def test_v_prefix(self):
        self.assertTrue(satisfies("v1.2.3", "v1.2.3"))
        self.assertTrue(satisfies("1.2.3", ">=v1.2.0"))

    def test_build_ignored(self):
        self.assertTrue(satisfies("1.2.3+build.5", "1.2.3"))


class WildcardTests(unittest.TestCase):
    def test_star(self):
        self.assertTrue(satisfies("0.0.3", "*"))
        self.assertTrue(satisfies("9.9.9", ""))

    def test_star_does_not_match_prerelease(self):
        self.assertFalse(satisfies("1.0.0-alpha", "*"))
        self.assertFalse(satisfies("1.0.0-alpha", ""))

    def test_x_forms(self):
        self.assertTrue(satisfies("1.2.9", "1.2.x"))
        self.assertTrue(satisfies("1.2.9", "1.2"))
        self.assertFalse(satisfies("1.3.0", "1.2.x"))
        self.assertTrue(satisfies("1.9.9", "1.x"))
        self.assertFalse(satisfies("2.0.0", "1.x"))
        self.assertTrue(satisfies("1.0.0", "x"))


class TildeTests(unittest.TestCase):
    def test_tilde(self):
        self.assertTrue(satisfies("1.2.3", "~1.2.3"))
        self.assertTrue(satisfies("1.2.9", "~1.2.3"))
        self.assertFalse(satisfies("1.3.0", "~1.2.3"))
        self.assertTrue(satisfies("1.2.0", "~1.2"))
        self.assertFalse(satisfies("1.3.0", "~1.2"))
        self.assertTrue(satisfies("1.9.9", "~1"))
        self.assertFalse(satisfies("2.0.0", "~1"))

    def test_tilde_prerelease(self):
        self.assertTrue(satisfies("1.2.3-beta.4", "~1.2.3-beta.2"))
        self.assertFalse(satisfies("1.2.3-beta.1", "~1.2.3-beta.2"))


class CaretTests(unittest.TestCase):
    def test_caret(self):
        self.assertTrue(satisfies("1.9.9", "^1.2.3"))
        self.assertFalse(satisfies("1.2.2", "^1.2.3"))
        self.assertTrue(satisfies("0.2.9", "^0.2.3"))
        self.assertFalse(satisfies("0.3.0", "^0.2.3"))
        self.assertTrue(satisfies("0.0.3", "^0.0.3"))
        self.assertFalse(satisfies("0.0.4", "^0.0.3"))

    def test_caret_partial(self):
        self.assertTrue(satisfies("1.2.0", "^1.2"))
        self.assertFalse(satisfies("2.0.0", "^1.2"))
        self.assertTrue(satisfies("0.2.5", "^0.2"))
        self.assertFalse(satisfies("0.3.0", "^0.2"))
        self.assertTrue(satisfies("0.0.0", "^0.0"))
        self.assertFalse(satisfies("0.1.0", "^0.0"))
        self.assertTrue(satisfies("0.9.9", "^0.x"))
        self.assertFalse(satisfies("1.0.0", "^0.x"))
        self.assertTrue(satisfies("1.9.9", "^1.x"))

    def test_caret_prerelease(self):
        self.assertTrue(satisfies("1.2.3-beta.4", "^1.2.3-beta.2"))
        self.assertFalse(satisfies("1.2.4-beta.9", "^1.2.3-beta.2"))
        self.assertFalse(satisfies("2.0.0-alpha", "^1.2.3"))


class ComparatorTests(unittest.TestCase):
    def test_operators(self):
        self.assertTrue(satisfies("1.2.4", ">1.2.3"))
        self.assertFalse(satisfies("1.2.3", ">1.2.3"))
        self.assertTrue(satisfies("1.2.3", ">=1.2.3"))
        self.assertTrue(satisfies("1.2.2", "<1.2.3"))
        self.assertTrue(satisfies("1.2.3", "<=1.2.3"))
        self.assertFalse(satisfies("1.2.4", "<=1.2.3"))

    def test_partial_operators(self):
        self.assertTrue(satisfies("1.2.0", ">=1.2"))
        self.assertFalse(satisfies("1.2.9", ">1.2"))
        self.assertTrue(satisfies("1.3.0", ">1.2"))
        self.assertFalse(satisfies("1.3.0", "<=1.2"))
        self.assertTrue(satisfies("1.2.9", "<=1.2"))
        self.assertFalse(satisfies("1.2.0", "<1.2"))
        self.assertTrue(satisfies("1.0.0", ">=1"))
        self.assertFalse(satisfies("1.0.0", ">1"))
        self.assertTrue(satisfies("2.0.0", ">1.x"))

    def test_operator_with_space(self):
        self.assertTrue(satisfies("1.2.3", ">= 1.2.3 < 2.0.0"))

    def test_wildcard_operator(self):
        self.assertTrue(satisfies("1.2.3", ">=*"))
        self.assertFalse(satisfies("1.2.3", ">x"))
        self.assertFalse(satisfies("1.2.3", "<x"))

    def test_impossible_set(self):
        self.assertFalse(satisfies("1.2.3", ">1.2.3 <1.2.3"))


class HyphenTests(unittest.TestCase):
    def test_hyphen(self):
        self.assertTrue(satisfies("1.2.3", "1.2.3 - 2.3.4"))
        self.assertTrue(satisfies("2.3.4", "1.2.3 - 2.3.4"))
        self.assertFalse(satisfies("2.3.5", "1.2.3 - 2.3.4"))

    def test_hyphen_partial(self):
        self.assertTrue(satisfies("1.2.0", "1.2 - 2.3.4"))
        self.assertFalse(satisfies("1.1.9", "1.2 - 2.3.4"))
        self.assertTrue(satisfies("2.3.9", "1.2.3 - 2.3"))
        self.assertFalse(satisfies("2.4.0", "1.2.3 - 2.3"))
        self.assertTrue(satisfies("2.9.9", "1.2.3 - 2"))
        self.assertFalse(satisfies("3.0.0", "1.2.3 - 2"))

    def test_hyphen_prerelease_left(self):
        self.assertTrue(satisfies("1.2.3-beta.2", "1.2.3-beta.2 - 2.0.0"))
        self.assertFalse(satisfies("1.2.3-beta.1", "1.2.3-beta.2 - 2.0.0"))


class OrTests(unittest.TestCase):
    def test_or(self):
        self.assertTrue(satisfies("1.2.3", "1.2.3 || >=2.0.0"))
        self.assertTrue(satisfies("2.5.0", "1.2.3 || >=2.0.0"))
        self.assertFalse(satisfies("1.9.0", "1.2.3 || >=2.0.0"))

    def test_or_three_groups(self):
        self.assertTrue(satisfies("3.0.0", "1.0.0 || 2.0.0 || 3.0.0"))
        self.assertFalse(satisfies("2.5.0", "1.0.0 || 2.0.0 || 3.0.0"))

    def test_or_with_wildcard_side(self):
        self.assertTrue(satisfies("9.9.9", "1.2.3 || *"))


class PrereleaseTests(unittest.TestCase):
    def test_prerelease_needs_matching_comparator(self):
        self.assertTrue(satisfies("1.0.0-alpha.3", ">1.0.0-alpha.2"))
        self.assertFalse(satisfies("3.4.5-alpha.9", ">1.0.0-alpha.2"))
        self.assertFalse(satisfies("1.0.0-alpha.3", ">=1.0.0"))
        self.assertTrue(satisfies("1.0.0-alpha.3", "=1.0.0-alpha.3"))
        self.assertTrue(satisfies("1.0.0-beta", "^1.0.0-alpha"))
        self.assertFalse(satisfies("1.0.1-beta", "^1.0.0-alpha"))

    def test_release_not_blocked(self):
        self.assertTrue(satisfies("1.2.3", "^1.2.3-beta.2"))
        self.assertTrue(satisfies("1.2.3-beta.9", "^1.2.3-beta.2"))
        self.assertFalse(satisfies("1.2.3-beta.1", "^1.2.3-beta.2"))

    def test_prerelease_ordering(self):
        self.assertFalse(satisfies("1.0.0-alpha", ">1.0.0-alpha.1"))


class InvalidTests(unittest.TestCase):
    def test_invalid_versions(self):
        for bad in ["1.2", "1", "1.2.3.4", "a.b.c", "1.02.3", "1.2.3-01", "", "1.2.3-"]:
            self.assertFalse(satisfies(bad, ">=1.0.0"), bad)

    def test_invalid_ranges(self):
        for bad in ["banana", ">=1.2.3.4", ">=x <", "1.2.3 -", "^", "~1.2-beta"]:
            self.assertFalse(satisfies("1.2.3", bad), bad)

    def test_valid_edge_versions(self):
        self.assertTrue(satisfies("1.2.3-0", "1.2.3-0"))
        self.assertTrue(satisfies("1.2.3+01", ">=1.2.3"))
        self.assertTrue(satisfies("1.2.3-alpha.2", "1.2.3-alpha.2"))


class CompareTests(unittest.TestCase):
    def test_numeric(self):
        self.assertEqual(compare("1.2.3", "1.2.4"), -1)
        self.assertEqual(compare("2.0.0", "1.9.9"), 1)
        self.assertEqual(compare("1.0.0", "1.0.0"), 0)

    def test_prerelease_below_release(self):
        self.assertEqual(compare("1.0.0-alpha", "1.0.0"), -1)
        self.assertEqual(compare("1.0.0", "1.0.0-alpha"), 1)

    def test_prerelease_identifiers(self):
        self.assertEqual(compare("1.0.0-alpha", "1.0.0-alpha.1"), -1)
        self.assertEqual(compare("1.0.0-alpha.1", "1.0.0-alpha.beta"), -1)
        self.assertEqual(compare("1.0.0-1", "1.0.0-alpha"), -1)
        self.assertEqual(compare("1.0.0-2", "1.0.0-10"), -1)
        self.assertEqual(compare("1.0.0-alpha.1", "1.0.0-beta"), -1)

    def test_build_ignored(self):
        self.assertEqual(compare("1.0.0+a", "1.0.0+b"), 0)

    def test_v_prefix(self):
        self.assertEqual(compare("v1.2.3", "1.10.0"), -1)

    def test_invalid_raises(self):
        with self.assertRaises(ValueError):
            compare("1.2", "1.2.3")
        with self.assertRaises(ValueError):
            compare("1.2.3", "not.a.version")


if __name__ == "__main__":
    unittest.main()
