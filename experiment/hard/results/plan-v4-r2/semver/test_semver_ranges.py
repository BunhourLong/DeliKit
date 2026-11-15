"""Tests for npm-compatible version range checking in semver.py."""

import unittest

from semver import compare, satisfies


class SatisfiesTable(unittest.TestCase):
    """Truth-table style checks against node-semver's default semantics."""

    def assert_table(self, table):
        for version, rng, expected in table:
            with self.subTest(version=version, range=rng):
                self.assertEqual(satisfies(version, rng), expected,
                                 "satisfies(%r, %r) should be %s"
                                 % (version, rng, expected))

    def test_exact_and_operators(self):
        self.assert_table([
            ("1.2.3", "1.2.3", True),
            ("1.2.4", "1.2.3", False),
            ("1.2.3", "=1.2.3", True),
            ("1.2.4", "=1.2.3", False),
            ("1.2.4", ">1.2.3", True),
            ("1.2.3", ">1.2.3", False),
            ("1.2.3", ">=1.2.3", True),
            ("1.2.2", ">=1.2.3", False),
            ("1.2.2", "<1.2.3", True),
            ("1.2.3", "<1.2.3", False),
            ("1.2.3", "<=1.2.3", True),
            ("1.2.4", "<=1.2.3", False),
            # operators with whitespace between op and version
            ("1.5.0", ">= 1.2.3 < 2.0.0", True),
            ("2.0.0", ">= 1.2.3 < 2.0.0", False),
        ])

    def test_partial_versions(self):
        self.assert_table([
            # bare `1.2` means >=1.2.0 <1.3.0
            ("1.2.0", "1.2", True),
            ("1.2.9", "1.2", True),
            ("1.3.0", "1.2", False),
            # bare `1` means >=1.0.0 <2.0.0
            ("1.0.0", "1", True),
            ("1.9.9", "1", True),
            ("2.0.0", "1", False),
            # operator'd partials
            ("1.3.0", ">1.2", True),
            ("1.2.9", ">1.2", False),
            ("2.0.0", ">1", True),
            ("1.9.9", ">1", False),
            ("1.2.0", ">=1.2", True),
            ("1.1.9", ">=1.2", False),
            ("1.1.0", "<1.2", True),
            ("1.2.0", "<1.2", False),
            ("1.2.9", "<=1.2", True),
            ("1.3.0", "<=1.2", False),
            ("2.0.0", "<=1", False),
        ])

    def test_wildcards(self):
        self.assert_table([
            ("1.2.3", "1.2.x", True),
            ("1.3.0", "1.2.x", False),
            ("1.2.3", "1.x", True),
            ("2.0.0", "1.x", False),
            ("1.2.3", "*", True),
            ("1.2.3", "x", True),
            ("1.2.3", "X", True),
            ("1.2.3", "x.x", True),
            ("1.2.3", "", True),
            ("1.2.3", ">=*", True),
            # wildcards with operators
            ("1.3.0", ">1.2.x", True),
            ("1.2.9", ">1.2.x", False),
            ("1.2.0", ">=1.x", True),
        ])

    def test_tilde_ranges(self):
        self.assert_table([
            ("1.2.3", "~1.2.3", True),
            ("1.2.9", "~1.2.3", True),
            ("1.3.0", "~1.2.3", False),
            ("1.2.2", "~1.2.3", False),
            ("1.2.0", "~1.2", True),
            ("1.2.9", "~1.2", True),
            ("1.3.0", "~1.2", False),
            ("1.0.0", "~1", True),
            ("1.9.9", "~1", True),
            ("2.0.0", "~1", False),
            ("0.2.3", "~0.2.3", True),
            ("0.2.9", "~0.2.3", True),
            ("0.3.0", "~0.2.3", False),
            ("0.2.3", "~0.2", True),
            ("0.3.0", "~0.2", False),
            ("1.2.3", "~>1.2.3", True),
            ("1.3.0", "~>1.2.3", False),
            # prerelease lower bound
            ("1.2.3-beta.2", "~1.2.3-beta.2", True),
            ("1.2.3-beta.4", "~1.2.3-beta.2", True),
            ("1.2.3-beta.1", "~1.2.3-beta.2", False),
            ("1.3.0-alpha", "~1.2.3-beta", False),
        ])

    def test_caret_ranges(self):
        self.assert_table([
            ("1.4.0", "^1.2.3", True),
            ("1.9.9", "^1.2.3", True),
            ("2.0.0", "^1.2.3", False),
            ("1.2.2", "^1.2.3", False),
            # 0.x: minor locks
            ("0.2.3", "^0.2.3", True),
            ("0.2.9", "^0.2.3", True),
            ("0.3.0", "^0.2.3", False),
            ("0.2.2", "^0.2.3", False),
            # 0.0.x: patch locks (effectively exact)
            ("0.0.3", "^0.0.3", True),
            ("0.0.4", "^0.0.3", False),
            ("0.0.2", "^0.0.3", False),
            # partial carets
            ("1.2.0", "^1.2", True),
            ("1.9.9", "^1.2", True),
            ("2.0.0", "^1.2", False),
            ("1.0.0", "^1", True),
            ("2.0.0", "^1", False),
            ("0.0.5", "^0.0.x", True),
            ("0.0.0", "^0.0.x", True),
            ("0.1.0", "^0.0.x", False),
            ("0.0.5", "^0.0", True),
            ("0.1.0", "^0.0", False),
            ("0.1.0", "^0.x", True),
            ("1.0.0", "^0.x", False),
            ("1.0.0", "^1.x", True),
            ("2.0.0", "^1.x", False),
            # prerelease carets
            ("1.2.3-beta.2", "^1.2.3-beta.2", True),
            ("1.2.3-beta.4", "^1.2.3-beta.2", True),
            ("1.2.3-beta.1", "^1.2.3-beta.2", False),
            ("1.2.4-beta", "^1.2.3-beta", False),
            ("1.3.0-alpha", "^1.2.3-beta", False),
            ("0.0.3-beta", "^0.0.3-beta", True),
            ("0.0.4-alpha", "^0.0.3-beta", False),
        ])

    def test_hyphen_ranges(self):
        self.assert_table([
            ("1.2.3", "1.2.3 - 2.3.4", True),
            ("2.3.4", "1.2.3 - 2.3.4", True),
            ("1.2.2", "1.2.3 - 2.3.4", False),
            ("2.3.5", "1.2.3 - 2.3.4", False),
            ("1.2.0", "1.2 - 2.3.4", True),
            ("2.3.4", "1.2 - 2.3.4", True),
            ("1.1.9", "1.2 - 2.3.4", False),
            ("2.3.9", "1.2.3 - 2.3", True),
            ("2.4.0", "1.2.3 - 2.3", False),
            ("2.9.9", "1.2.3 - 2", True),
            ("3.0.0", "1.2.3 - 2", False),
            ("1.2.9", "1.2.x - 1.3.x", True),
            ("1.4.0", "1.2.x - 1.3.x", False),
        ])

    def test_or_ranges(self):
        self.assert_table([
            ("1.2.3", "1.2.3 || 2.0.0", True),
            ("2.0.0", "1.2.3 || 2.0.0", True),
            ("1.3.0", "1.2.3 || 2.0.0", False),
            ("1.5.0", "~1.2.3 || ^1.4.5", True),
            ("1.4.0", "~1.2.3 || ^1.4.5", False),
            ("1.6.0", "~1.2.3 || ^1.4.5", True),
            ("1.2.3", "1.2.3 || >=2 <3", True),
            ("2.5.0", "1.2.3 || >=2 <3", True),
            ("3.0.0", "1.2.3 || >=2 <3", False),
        ])

    def test_prerelease_gating(self):
        self.assert_table([
            # prereleases do not satisfy ranges without a matching prerelease
            ("1.2.3-beta", "^1.2.3", False),
            ("1.2.3-beta", "*", False),
            ("1.2.3-beta", "", False),
            ("1.2.3-beta", ">=1.2.3", False),
            ("1.2.3-beta", "1.2.x", False),
            ("1.3.0-alpha", "~1.2.3", False),
            # same [major, minor, patch] with prerelease in the range allows it
            ("1.2.3-beta", ">=1.2.3-beta", True),
            ("1.2.3-beta", "=1.2.3-beta", True),
            ("1.2.3-beta.2", ">=1.2.3-beta", True),
            ("1.2.3-beta", ">=1.2.3-beta <2.0.0", True),
            ("1.2.3-beta", "1.2.3-beta.1", False),
            # different tuple -> gated off even though comparators pass
            ("1.3.0-alpha", ">=1.2.3-beta <2.0.0", False),
            ("1.2.4-beta", ">=1.2.3-beta", False),
            # non-prerelease versions are unaffected
            ("1.2.4", ">=1.2.3-beta", True),
        ])

    def test_v_prefix_and_build_metadata(self):
        self.assert_table([
            ("v1.2.3", "^1.2.3", True),
            ("1.2.3", "=v1.2.3", True),
            ("v1.4.0", "^v1.2.3", True),
            ("v1.2.3", "1.2.3", True),
            # build metadata is ignored on both sides
            ("1.2.3+build.5", "1.2.3", True),
            ("1.2.3", "1.2.3+build.4", True),
            ("1.2.3+abc", "1.2.3+def", True),
            ("1.2.3+abc", "^1.2.0", True),
        ])

    def test_invalid_versions_and_ranges(self):
        self.assert_table([
            # invalid versions -> False
            ("abc", "^1.0.0", False),
            ("1.2", "^1.0.0", False),
            ("1", "^1.0.0", False),
            ("", "^1.0.0", False),
            ("=1.2.3", "1.2.3", False),
            ("01.2.3", "*", False),
            ("1.02.3", "*", False),
            ("1.2.3-01", "^1.0.0", False),
            ("1.2.3+", "*", False),
            ("1.2.3+", "*", False),
            ("1.2.3+a..b", "*", False),
            ("1.2.3-rc+", "*", False),
            # invalid ranges -> False
            ("1.2.3", "not-a-range", False),
            ("1.2.3", ">=abc", False),
            ("1.2.3", ">=1.2.3, <2.0.0", False),
            ("1.2.3", "1.2.3, 2.0.0", False),
            ("1.2.3", "1.2.3 - ", False),
            ("1.2.3", ">", False),
            ("1.2.3", "1.2.x.3", False),
            ("1.2.3", "x.2.3", False),
            ("1.2.3", "==1.2.3", False),
            ("1.2.3", ">=1.2.3 || >=", False),
        ])

    def test_multiple_conditions_and_whitespace(self):
        self.assert_table([
            ("1.5.0", ">=1.2.3 <2.0.0", True),
            ("1.2.2", ">=1.2.3 <2.0.0", False),
            ("2.0.0", ">=1.2.3 <2.0.0", False),
            ("1.2.5", ">1.2.3 <=1.2.5", True),
            ("1.2.6", ">1.2.3 <=1.2.5", False),
            ("1.4.0", ">=1.2.0 <2.0.0 >=1.4.0", True),
            ("1.3.9", ">=1.2.0 <2.0.0 >=1.4.0", False),
        ])


class CompareTests(unittest.TestCase):
    def test_basic(self):
        self.assertEqual(compare("1.2.3", "1.10.0"), -1)
        self.assertEqual(compare("1.10.0", "1.2.3"), 1)
        self.assertEqual(compare("1.0.0", "1.0.0"), 0)
        self.assertEqual(compare("2.0.0", "1.9.9"), 1)
        self.assertEqual(compare("1.2.3", "1.2.4"), -1)
        self.assertEqual(compare("1.2.3", "1.3.0"), -1)

    def test_v_prefix_and_build_metadata(self):
        self.assertEqual(compare("v1.2.3", "1.10.0"), -1)
        self.assertEqual(compare("v1.2.3", "v1.2.3"), 0)
        self.assertEqual(compare("1.2.3+build.1", "1.2.3+build.2"), 0)
        self.assertEqual(compare("1.2.3+abc", "1.2.3"), 0)

    def test_prerelease_identifiers(self):
        cases = [
            ("1.0.0-alpha", "1.0.0", -1),
            ("1.0.0", "1.0.0-alpha", 1),
            ("1.0.0-alpha", "1.0.0-alpha.1", -1),
            ("1.0.0-alpha.1", "1.0.0-alpha.beta", -1),   # numeric < alphanumeric
            ("1.0.0-alpha.beta", "1.0.0-beta", -1),
            ("1.0.0-beta", "1.0.0-beta.2", -1),
            ("1.0.0-beta.2", "1.0.0-beta.11", -1),        # numeric, not lexical
            ("1.0.0-beta.11", "1.0.0-rc.1", -1),
            ("1.0.0-rc.1", "1.0.0", -1),
            ("1.0.0-alpha", "1.0.0-alpha", 0),
            ("1.0.0-alpha.2", "1.0.0-alpha.10", -1),
        ]
        for a, b, expected in cases:
            with self.subTest(a=a, b=b):
                self.assertEqual(compare(a, b), expected)
                self.assertEqual(compare(b, a), -expected)

    def test_invalid_version_raises(self):
        for a, b in [("abc", "1.0.0"), ("1.0.0", "abc"), ("1.2", "1.0.0"),
                     ("1.0.0", "1.2"), ("", "1.0.0"), ("1.0.0", ""),
                     ("1.0.0-alpha.01", "1.0.0"), ("1.0.0+bad..", "1.0.0"),
                     ("2.0", "1.0.0")]:
            with self.subTest(a=a, b=b):
                self.assertRaises(ValueError, compare, a, b)


if __name__ == "__main__":
    unittest.main()
