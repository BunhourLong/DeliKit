"""Held-out suite for the semver task. Every expected answer was produced by
npm's semver package (7.8.5); see gen/semver_cases.js."""
import json
import unittest

from semver import compare, satisfies

CASES = json.loads(r'''{"sat": {"caret": [["^1.2.3", [["1.2.3", true], ["1.9.0", true], ["2.0.0", false], ["1.2.2", false]]], ["^1.2", [["1.2.0", true], ["1.1.9", false], ["1.99.0", true]]], ["^1", [["1.0.0", true], ["2.0.0", false], ["0.9.9", false]]]], "caret_zero": [["^0.2.3", [["0.2.3", true], ["0.2.9", true], ["0.3.0", false], ["0.2.2", false]]], ["^0.0.3", [["0.0.3", true], ["0.0.4", false]]], ["^0.0", [["0.0.5", true], ["0.1.0", false]]], ["^0", [["0.9.9", true], ["1.0.0", false]]], ["^0.0.x", [["0.0.7", true], ["0.1.0", false]]], ["^0.x", [["0.5.0", true], ["1.0.0", false]]]], "tilde": [["~1.2.3", [["1.2.3", true], ["1.2.99", true], ["1.3.0", false]]], ["~1.2", [["1.2.0", true], ["1.3.0", false]]], ["~1", [["1.9.9", true], ["2.0.0", false]]], ["~0.2.3", [["0.2.4", true], ["0.3.0", false]]], ["~0", [["0.9.0", true], ["1.0.0", false]]]], "x_ranges": [["1.x", [["1.0.0", true], ["1.9.9", true], ["2.0.0", false]]], ["1.2.*", [["1.2.7", true], ["1.3.0", false]]], ["*", [["0.0.0", true], ["9.9.9", true]]], ["", [["1.2.3", true]]], ["1", [["1.5.0", true], ["2.0.0", false]]], ["1.2", [["1.2.9", true], ["1.3.0", false]]], ["X", [["3.0.0", true]]], ["1.X.x", [["1.4.4", true], ["2.0.0", false]]]], "hyphen": [["1.2.3 - 2.3.4", [["1.2.3", true], ["2.3.4", true], ["2.3.5", false], ["1.2.2", false]]], ["1.2 - 2.3.4", [["1.2.0", true], ["1.1.9", false]]], ["1.2.3 - 2.3", [["2.3.9", true], ["2.4.0", false]]], ["1.2.3 - 2", [["2.9.9", true], ["3.0.0", false]]], ["1 - 2", [["0.9.9", false], ["1.0.0", true], ["2.9.0", true], ["3.0.0", false]]]], "comparators": [[">=1.2.3 <2.0.0", [["1.2.3", true], ["1.9.9", true], ["2.0.0", false]]], [">1.2.3", [["1.2.3", false], ["1.2.4", true]]], ["<1.2.3", [["1.2.2", true], ["1.2.3", false]]], ["=1.2.3", [["1.2.3", true], ["1.2.4", false]]], ["1.2.3", [["1.2.3", true], ["1.2.4", false]]], ["<=1.2.3", [["1.2.3", true], ["1.2.4", false]]]], "partial_comparators": [[">1.2", [["1.2.9", false], ["1.3.0", true]]], [">1", [["1.9.9", false], ["2.0.0", true]]], ["<=1.2", [["1.2.9", true], ["1.3.0", false]]], ["<1.2", [["1.1.9", true], ["1.2.0", false]]], [">=1.2", [["1.1.9", false], ["1.2.0", true]]], ["<=1", [["1.9.9", true], ["2.0.0", false]]]], "or_sets": [["1.2.7 || >=1.2.9 <2.0.0", [["1.2.7", true], ["1.2.8", false], ["1.2.9", true], ["2.0.0", false]]], ["^1 || ^3", [["1.5.0", true], ["2.5.0", false], ["3.5.0", true]]], ["<1.0.0 || >=2.0.0", [["0.5.0", true], ["1.5.0", false], ["2.0.0", true]]]], "prerelease_needs_same_tuple": [[">1.2.3-alpha.3", [["1.2.3-alpha.7", true], ["1.2.3-alpha.3", false], ["3.4.5-alpha.9", false], ["3.4.5", true], ["1.2.3", true]]], ["^1.2.3", [["1.2.4-beta.1", false], ["1.3.0-rc.1", false]]], ["*", [["1.0.0-rc.1", false]]], [">=1.0.0-rc.1", [["1.0.0-rc.2", true], ["1.0.0", true], ["1.0.1-rc.1", false], ["1.0.0-beta", false]]], ["<2.0.0", [["2.0.0-rc.1", false], ["1.9.9-rc.1", false]]]], "prerelease_in_ranges": [["^1.2.3-beta.2", [["1.2.3-beta.2", true], ["1.2.3-beta.4", true], ["1.2.3", true], ["1.2.4-beta.2", false], ["1.5.0", true], ["1.2.3-beta.1", false]]], ["~1.2.3-beta.2", [["1.2.3-beta.4", true], ["1.2.4", true], ["1.3.0", false]]], ["^0.0.3-beta", [["0.0.3-pr.2", true], ["0.0.3", true], ["0.0.4", false]]], ["1.2.3-a - 1.2.3", [["1.2.3-b", true], ["1.2.3", true], ["1.2.2", false]]], ["1.2.3-alpha", [["1.2.3-alpha", true], ["1.2.3", false]]]], "prerelease_precedence": [[">1.0.0-alpha.9", [["1.0.0-alpha.10", true], ["1.0.0-alpha.beta", true], ["1.0.0-alpha", false]]], [">1.0.0-alpha.beta", [["1.0.0-beta", true], ["1.0.0-alpha.1", false]]], [">1.0.0-rc.1", [["1.0.0-rc.1.0", true], ["1.0.0-rc.01", false]]], ["<1.0.0-beta.11", [["1.0.0-beta.2", true], ["1.0.0-beta.x", false]]]], "build_metadata": [["1.2.3", [["1.2.3+build.5", true], ["1.2.3-rc.1+b", false]]], [">1.2.3", [["1.2.3+zzz", false]]]], "spacing_and_prefixes": [[" >=1.2.3   <2 ", [["1.5.0", true]]], ["v1.2.3", [["1.2.3", true]]]], "version_forms": [["*", [["v1.2.3", true], ["1.2", false], ["1", false], ["01.2.3", false], ["1.2.3.4", false], ["1.2.3-", false], ["1.2.3-01", false], ["1.2.3+", false], ["a.b.c", false], ["", false], ["1.2.3-a..b", false], ["-1.2.3", false]]]], "invalid_ranges": [["not a range", [["1.2.3", false]]], [">=1.2.3 <", [["1.5.0", false]]], ["1.2.3.4", [["1.2.3", false]]], ["^^1.2.3", [["1.2.3", false]]], ["01.2.3", [["1.2.3", false]]], ["blerg || 1.x", [["1.0.0", false]]]]}, "cmp": {"compare_core": [["1.2.3", "1.2.3", 0, 0], ["1.2.3", "1.2.4", -1, 1], ["2.0.0", "1.99.99", 1, -1], ["1.10.0", "1.9.0", 1, -1], ["v1.2.3", "1.2.3", 0, 0]], "compare_prerelease": [["1.0.0-alpha", "1.0.0", -1, 1], ["1.0.0-alpha", "1.0.0-alpha.1", -1, 1], ["1.0.0-alpha.1", "1.0.0-alpha.beta", -1, 1], ["1.0.0-alpha.beta", "1.0.0-beta", -1, 1], ["1.0.0-beta.2", "1.0.0-beta.11", -1, 1], ["1.0.0-beta.11", "1.0.0-rc.1", -1, 1], ["1.0.0-rc.1", "1.0.0", -1, 1], ["1.0.0-a", "1.0.0-B", 1, -1], ["1.0.0-1", "1.0.0-a", -1, 1], ["1.0.0-a-b", "1.0.0-a", 1, -1], ["1.0.0-0", "1.0.0-0.0", -1, 1]], "compare_build": [["1.2.3+a", "1.2.3+b", 0, 0], ["1.2.3-rc+z", "1.2.3-rc", 0, 0], ["1.2.3+1", "1.2.4+0", -1, 1]]}, "bad": [["1.2", "1.2.3", true], ["1.2.3", "x", true], ["", "1.0.0", true], ["01.0.0", "1.0.0", true], ["1.0.0-01", "1.0.0", true]]}''')


class HeldOut(unittest.TestCase):
    def test_compare_invalid_raises(self):
        for a, b, _ in CASES["bad"]:
            with self.subTest(a=a, b=b):
                with self.assertRaises(ValueError):
                    compare(a, b)


def _sat(rows):
    def test(self):
        for range_, versions in rows:
            for version, want in versions:
                with self.subTest(range=range_, version=version):
                    self.assertIs(satisfies(version, range_), want)
    return test


def _cmp(rows):
    def test(self):
        for a, b, forward, backward in rows:
            with self.subTest(a=a, b=b):
                self.assertEqual(compare(a, b), forward)
                self.assertEqual(compare(b, a), backward)
    return test


for _family, _rows in CASES["sat"].items():
    setattr(HeldOut, "test_" + _family, _sat(_rows))
for _family, _rows in CASES["cmp"].items():
    setattr(HeldOut, "test_" + _family, _cmp(_rows))
