"""satisfies() behaviour, ported from node-semver's own fixtures
(test/fixtures/range-include.js and range-exclude.js, plus
test/integration/whitespace.js — default-option entries only)."""

import unittest

from semver import satisfies


# (range, version): satisfies(version, range) is True
INCLUDE = [
    ("1.0.0 - 2.0.0", "1.2.3"),
    ("^1.2.3+build", "1.2.3"),
    ("^1.2.3+build", "1.3.0"),
    ("1.2.3-pre+asdf - 2.4.3-pre+asdf", "1.2.3"),
    ("1.2.3-pre+asdf - 2.4.3-pre+asdf", "1.2.3-pre.2"),
    ("1.2.3-pre+asdf - 2.4.3-pre+asdf", "2.4.3-alpha"),
    ("1.2.3+asdf - 2.4.3+asdf", "1.2.3"),
    ("1.0.0", "1.0.0"),
    (">=*", "0.2.4"),
    ("", "1.0.0"),
    ("*", "1.2.3"),
    ("*", "v1.2.3"),
    (">=1.0.0", "1.0.0"),
    (">=1.0.0", "1.0.1"),
    (">=1.0.0", "1.1.0"),
    (">1.0.0", "1.0.1"),
    (">1.0.0", "1.1.0"),
    ("<=2.0.0", "2.0.0"),
    ("<=2.0.0", "1.9999.9999"),
    ("<=2.0.0", "0.2.9"),
    ("<2.0.0", "1.9999.9999"),
    ("<2.0.0", "0.2.9"),
    (">= 1.0.0", "1.0.0"),
    (">=  1.0.0", "1.0.1"),
    (">=   1.0.0", "1.1.0"),
    ("> 1.0.0", "1.0.1"),
    (">  1.0.0", "1.1.0"),
    ("<=   2.0.0", "2.0.0"),
    ("<= 2.0.0", "1.9999.9999"),
    ("<=  2.0.0", "0.2.9"),
    ("<    2.0.0", "1.9999.9999"),
    ("<\t2.0.0", "0.2.9"),
    (">=0.1.97", "v0.1.97"),
    ("0.1.20 || 1.2.4", "1.2.4"),
    (">=0.2.3 || <0.0.1", "0.0.0"),
    (">=0.2.3 || <0.0.1", "0.2.3"),
    (">=0.2.3 || <0.0.1", "0.2.4"),
    ("||", "1.3.4"),
    ("2.x.x", "2.1.3"),
    ("1.2.x", "1.2.3"),
    ("1.2.x || 2.x", "2.1.3"),
    ("1.2.x || 2.x", "1.2.3"),
    ("x", "1.2.3"),
    ("2.*.*", "2.1.3"),
    ("1.2.*", "1.2.3"),
    ("1.2.* || 2.*", "2.1.3"),
    ("1.2.* || 2.*", "1.2.3"),
    ("2", "2.1.2"),
    ("2.3", "2.3.1"),
    ("~0.0.1", "0.0.1"),
    ("~0.0.1", "0.0.2"),
    ("~x", "0.0.9"),
    ("~2", "2.0.9"),
    ("~2.4", "2.4.0"),
    ("~2.4", "2.4.5"),
    ("~>3.2.1", "3.2.2"),
    ("~1", "1.2.3"),
    ("~>1", "1.2.3"),
    ("~> 1", "1.2.3"),
    ("~1.0", "1.0.2"),
    ("~ 1.0", "1.0.2"),
    ("~ 1.0.3", "1.0.12"),
    ("~v0.5.4-pre", "0.5.5"),
    ("~v0.5.4-pre", "0.5.4"),
    (">=1", "1.0.0"),
    (">= 1", "1.0.0"),
    ("<1.2", "1.1.1"),
    ("< 1.2", "1.1.1"),
    ("=0.7.x", "0.7.2"),
    ("<=0.7.x", "0.7.2"),
    (">=0.7.x", "0.7.2"),
    ("<=0.7.x", "0.6.2"),
    ("~1.2.1 >=1.2.3", "1.2.3"),
    ("~1.2.1 =1.2.3", "1.2.3"),
    ("~1.2.1 1.2.3", "1.2.3"),
    ("~1.2.1 >=1.2.3 1.2.3", "1.2.3"),
    ("~1.2.1 1.2.3 >=1.2.3", "1.2.3"),
    (">=1.2.1 1.2.3", "1.2.3"),
    ("1.2.3 >=1.2.1", "1.2.3"),
    (">=1.2.3 >=1.2.1", "1.2.3"),
    (">=1.2.1 >=1.2.3", "1.2.3"),
    (">=1.2", "1.2.8"),
    ("^1.2.3", "1.8.1"),
    ("^0.1.2", "0.1.2"),
    ("^0.1", "0.1.2"),
    ("^0.0.1", "0.0.1"),
    ("^1.2", "1.4.2"),
    ("^1.2 ^1", "1.4.2"),
    ("^1.2.3-alpha", "1.2.3-pre"),
    ("^1.2.0-alpha", "1.2.0-pre"),
    ("^0.0.1-alpha", "0.0.1-beta"),
    ("^0.0.1-alpha", "0.0.1"),
    ("^0.1.1-alpha", "0.1.1-beta"),
    ("^x", "1.2.3"),
    ("x - 1.0.0", "0.9.7"),
    ("x - 1.x", "0.9.7"),
    ("1.0.0 - x", "1.9.7"),
    ("1.x - x", "1.9.7"),
    ("<=7.x", "7.9.9"),
    # from test/integration/whitespace.js (trimmed to a sane size)
    ("1.2.3" + " " * 300 + "<1.3.0", "1.2.3"),
    (">= " + "v" * 300 + "1", "1.2.3"),
]

# (range, version): satisfies(version, range) is False
EXCLUDE = [
    ("1.0.0 - 2.0.0", "2.2.3"),
    ("1.2.3+asdf - 2.4.3+asdf", "1.2.3-pre.2"),
    ("1.2.3+asdf - 2.4.3+asdf", "2.4.3-alpha"),
    ("^1.2.3+build", "2.0.0"),
    ("^1.2.3+build", "1.2.0"),
    ("^1.2.3", "1.2.3-pre"),
    ("^1.2", "1.2.0-pre"),
    (">1.2", "1.3.0-beta"),
    ("<=1.2.3", "1.2.3-beta"),
    ("^1.2.3", "1.2.3-beta"),
    ("=0.7.x", "0.7.0-asdf"),
    (">=0.7.x", "0.7.0-asdf"),
    ("<=0.7.x", "0.7.0-asdf"),
    ("1.0.0", "1.0.1"),
    (">=1.0.0", "0.0.0"),
    (">=1.0.0", "0.0.1"),
    (">=1.0.0", "0.1.0"),
    (">1.0.0", "0.0.1"),
    (">1.0.0", "0.1.0"),
    ("<=2.0.0", "3.0.0"),
    ("<=2.0.0", "2.9999.9999"),
    ("<=2.0.0", "2.2.9"),
    ("<2.0.0", "2.9999.9999"),
    ("<2.0.0", "2.2.9"),
    (">=0.1.97", "v0.1.93"),
    ("0.1.20 || 1.2.4", "1.2.3"),
    (">=0.2.3 || <0.0.1", "0.0.3"),
    (">=0.2.3 || <0.0.1", "0.2.2"),
    ("2.x.x", "1.1.3"),
    ("2.x.x", "3.1.3"),
    ("1.2.x", "1.3.3"),
    ("1.2.x || 2.x", "3.1.3"),
    ("1.2.x || 2.x", "1.1.3"),
    ("2.*.*", "1.1.3"),
    ("2.*.*", "3.1.3"),
    ("1.2.*", "1.3.3"),
    ("1.2.* || 2.*", "3.1.3"),
    ("1.2.* || 2.*", "1.1.3"),
    ("2", "1.1.2"),
    ("2.3", "2.4.1"),
    ("~0.0.1", "0.1.0-alpha"),
    ("~0.0.1", "0.1.0"),
    ("~2.4", "2.5.0"),
    ("~2.4", "2.3.9"),
    ("~>3.2.1", "3.3.2"),
    ("~>3.2.1", "3.2.0"),
    ("~1", "0.2.3"),
    ("~>1", "2.2.3"),
    ("~1.0", "1.1.0"),
    ("<1", "1.0.0"),
    (">=1.2", "1.1.1"),
    ("~v0.5.4-beta", "0.5.4-alpha"),
    ("=0.7.x", "0.8.2"),
    (">=0.7.x", "0.6.2"),
    ("<0.7.x", "0.7.2"),
    ("<1.2.3", "1.2.3-beta"),
    ("=1.2.3", "1.2.3-beta"),
    (">1.2", "1.2.8"),
    ("^0.0.1", "0.0.2-alpha"),
    ("^0.0.1", "0.0.2"),
    ("^1.2.3", "2.0.0-alpha"),
    ("^1.2.3", "1.2.2"),
    ("^1.2", "1.1.9"),
    ("2.x", "3.0.0-pre.0"),
    (">=1.0.0 <1.1.0", "1.1.0"),
    (">=1.0.0 <1.1.0", "1.1.0-pre"),
    (">=1.0.0 <1.1.0-pre", "1.1.0-pre"),
    ("1.1.x", "1.0.0-a"),
    ("1.1.x", "1.1.0-a"),
    ("1.1.x", "1.2.0-a"),
    ("1.x", "1.0.0-a"),
    ("1.x", "1.1.0-a"),
    ("1.x", "1.2.0-a"),
    # invalid versions never satisfy, but must not raise
    ("*", "not a version"),
    (">=2", "glorp"),
    # from test/integration/whitespace.js (trimmed to a sane size)
    ("v" * 300, "1.2.3"),
    ("1.2.3 " + "0" * 300 + " <1.3.0", "1.2.3"),
    ("> invalid", "1.2.3"),
]


class IncludeTests(unittest.TestCase):
    def test_include(self):
        for range_str, version in INCLUDE:
            with self.subTest(range=range_str, version=version):
                self.assertTrue(satisfies(version, range_str))


class ExcludeTests(unittest.TestCase):
    def test_exclude(self):
        for range_str, version in EXCLUDE:
            with self.subTest(range=range_str, version=version):
                self.assertFalse(satisfies(version, range_str))


class PrereleaseRuleTests(unittest.TestCase):
    """A prerelease version only matches if some comparator has a prerelease
    with the same [major, minor, patch] tuple."""

    def test_wildcards_do_not_admit_prereleases(self):
        self.assertFalse(satisfies("1.0.0-beta", ""))
        self.assertFalse(satisfies("1.0.0-beta", "*"))
        self.assertFalse(satisfies("1.0.0-beta", "x"))
        self.assertFalse(satisfies("1.0.0-beta", ">=1.0.0"))

    def test_same_tuple_comparator_admits_prereleases(self):
        self.assertTrue(satisfies("1.2.3-beta.2", ">=1.2.3-beta"))
        self.assertTrue(satisfies("1.2.3-beta.2", "^1.2.3-beta"))
        self.assertTrue(satisfies("1.2.3-beta.2", "^1.2.3-alpha"))
        self.assertTrue(satisfies("1.2.3-beta", "=1.2.3-beta"))
        self.assertTrue(satisfies("1.2.3-beta", "1.2.3-beta"))

    def test_other_tuples_stay_excluded(self):
        self.assertFalse(satisfies("1.2.4-beta", "^1.2.3-beta"))

    def test_upper_bounds_exclude_prereleases(self):
        self.assertFalse(satisfies("1.3.0-alpha", "~1.2.3"))
        self.assertFalse(satisfies("1.3.0-alpha", "^1.2.3"))
        self.assertFalse(satisfies("2.0.0-alpha", "^1.2.3"))
        self.assertFalse(satisfies("0.0.2-alpha", "^0.0.1"))

    def test_release_versions_are_never_excluded_by_the_rule(self):
        self.assertTrue(satisfies("1.2.3", "^1.2.3-alpha"))
        self.assertTrue(satisfies("0.0.1", "^0.0.1-alpha"))


class HyphenRangeTests(unittest.TestCase):
    def test_partial_hyphen_ranges(self):
        self.assertTrue(satisfies("2.3.4", "1.2.3 - 2.3"))
        self.assertFalse(satisfies("2.4.0", "1.2.3 - 2.3"))
        self.assertTrue(satisfies("2.9.9", "1.2.3 - 2"))
        self.assertFalse(satisfies("3.0.0", "1.2.3 - 2"))
        self.assertTrue(satisfies("1.2.3", "1.2.3 - 2.3.4"))
        self.assertFalse(satisfies("1.2.2", "1.2.3 - 2.3.4"))
        self.assertTrue(satisfies("1.2.3", "1.2 - 2.3.4"))


class InvalidRangeTests(unittest.TestCase):
    def test_invalid_ranges_do_not_match(self):
        for range_str in [
            "not-a-range",
            "1.2.3.4",
            ">",
            ">=",
            ">= abc",
            "x.2.3",  # x before a numeric component
            "1.x.3",  # x before a numeric patch
            "1.2.3 -",  # incomplete hyphen range
            "1.2.3.4 || ^1.0.0",  # an invalid set invalidates the whole range
        ]:
            with self.subTest(range=range_str):
                self.assertFalse(satisfies("1.2.3", range_str))

    def test_invalid_version_does_not_match(self):
        self.assertFalse(satisfies("", "*"))
        self.assertFalse(satisfies("1.2", "*"))


if __name__ == "__main__":
    unittest.main()
