"""compare() behaviour, ported from node-semver's own fixtures
(test/fixtures/comparisons.js, equality.js, invalid-versions.js and
valid-versions.js — strict/default-option entries)."""

import unittest

from semver import compare


# (greater, lesser): compare(greater, lesser) == 1
COMPARISONS = [
    ("0.0.0", "0.0.0-foo"),
    ("0.0.1", "0.0.0"),
    ("1.0.0", "0.9.9"),
    ("0.10.0", "0.9.0"),
    ("0.99.0", "0.10.0"),
    ("2.0.0", "1.2.3"),
    ("1.2.3", "1.2.3-asdf"),
    ("1.2.3", "1.2.3-4"),
    ("1.2.3", "1.2.3-4-foo"),
    ("1.2.3-5-foo", "1.2.3-5"),
    ("1.2.3-5", "1.2.3-4"),
    ("1.2.3-5-foo", "1.2.3-5-Foo"),
    ("3.0.0", "2.7.2+asdf"),
    ("1.2.3-a.10", "1.2.3-a.5"),
    ("1.2.3-a.b", "1.2.3-a.5"),
    ("1.2.3-a.b", "1.2.3-a"),
    ("1.2.3-a.b.c.10.d.5", "1.2.3-a.b.c.5.d.100"),
    ("1.2.3-r2", "1.2.3-r100"),
    ("1.2.3-r100", "1.2.3-R2"),
    # numeric prerelease identifiers sort below alphanumeric ones
    ("1.2.3-2", "1.2.3-1"),
    ("1.2.3-alpha", "1.2.3-1"),
    # more fields wins when all earlier fields are equal
    ("1.2.3-alpha.1", "1.2.3-alpha"),
]

# (left, right): compare(left, right) == 0
EQUAL = [
    ("1.2.3", "1.2.3"),
    ("1.2.3", "v1.2.3"),
    ("1.2.3", " 1.2.3 "),
    ("1.2.3", "\t1.2.3\n"),
    ("1.2.3-0", "v1.2.3-0"),
    ("1.2.3-beta", "v1.2.3-beta"),
    # build metadata is ignored when comparing
    ("1.2.3-beta+build", "1.2.3-beta+otherbuild"),
    ("1.2.3+build", "1.2.3+otherbuild"),
    ("  v1.2.3+build", "1.2.3+otherbuild"),
]

# From node-semver test/fixtures/valid-versions.js (plus whitespace/limit
# edges): these must parse, so compare() must accept them.
VALID = [
    "1.0.0",
    "2.1.0",
    "3.2.1",
    "v1.2.3",
    " 1.2.3 ",
    "\t1.2.3\n",
    "1.2.3-0",
    "1.2.3-123",
    "1.2.3-1.2.3",
    "1.2.3-1a",
    "1.2.3-a1",
    "1.2.3-alpha",
    "1.2.3-alpha.1",
    "1.2.3-alpha-1",
    "1.2.3-alpha-.-beta",
    "1.2.3+456",
    "1.2.3+build",
    "1.2.3+new-build",
    "1.2.3+build.1",
    "1.2.3+build.1a",
    "1.2.3+build.a1",
    "1.2.3+build.alpha.beta",
    "1.2.3-alpha+build",
    "9007199254740991.0.0",  # exactly MAX_SAFE_INTEGER is allowed
]

# From node-semver test/fixtures/invalid-versions.js (string entries) plus
# spec edges: these must make compare() raise ValueError.
INVALID = [
    "hello, world",
    "xyz",
    "",
    "1.2",  # missing patch
    "1.2.3.4",  # too many components
    "01.2.3",  # leading zero in major
    "1.02.3",  # leading zero in minor
    "1.2.03",  # leading zero in patch
    "1.2.3-01",  # leading zero in numeric prerelease identifier
    "1.2.3-",  # empty prerelease
    "1.2.3+",  # empty build
    "1.2.3+build+more",  # two plus signs
    "1.2.3-alpha..beta",  # empty prerelease identifier
    "=1.2.3",  # '=' prefix is loose-mode only
    "v 1.2.3",  # space after v is loose-mode only
    "vv1.2.3",  # at most one v
    "1. 2.3",  # space inside
    "1" * 255 + ".0.0",  # longer than MAX_LENGTH (256)
    "90071992547409910.0.0",  # major above MAX_SAFE_INTEGER
    "0.90071992547409910.0",
    "0.0.90071992547409910",
]


class CompareOrderingTests(unittest.TestCase):
    def test_pairs(self):
        for greater, lesser in COMPARISONS:
            with self.subTest(greater=greater, lesser=lesser):
                self.assertEqual(compare(greater, lesser), 1)
                self.assertEqual(compare(lesser, greater), -1)


class CompareEqualityTests(unittest.TestCase):
    def test_equal_pairs(self):
        for left, right in EQUAL:
            with self.subTest(left=left, right=right):
                self.assertEqual(compare(left, right), 0)
                self.assertEqual(compare(right, left), 0)


class CompareValidVersionTests(unittest.TestCase):
    def test_valid_versions_compare_equal_to_themselves(self):
        for version in VALID:
            with self.subTest(version=version):
                self.assertEqual(compare(version, version), 0)

    def test_max_safe_integer_is_not_exceeded(self):
        self.assertEqual(compare("9007199254740991.0.0", "1.0.0"), 1)


class CompareInvalidVersionTests(unittest.TestCase):
    def test_invalid_versions_raise_value_error(self):
        for bad in INVALID:
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    compare(bad, "1.2.3")
                with self.assertRaises(ValueError):
                    compare("1.2.3", bad)
                with self.assertRaises(ValueError):
                    compare(bad, bad)


class CompareSanityTests(unittest.TestCase):
    def test_transitivity_over_a_sample(self):
        sample = [
            "0.1.0",
            "0.2.0-alpha",
            "0.2.0",
            "1.0.0-rc.1",
            "1.0.0-rc.2",
            "1.0.0",
            "1.0.1+build",
            "1.1.0",
            "2.0.0",
        ]
        for i, earlier in enumerate(sample):
            for later in sample[i + 1:]:
                self.assertEqual(compare(earlier, later), -1, (earlier, later))


if __name__ == "__main__":
    unittest.main()
