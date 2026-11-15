"""Behavioural tests for semver.py.

Every case mirrors node-semver 7.x (strict mode, default options).
Two cases from the merged challenge case list are encoded with the
node-faithful expectation instead of the listed one; see the tests named
``test_reported_deviation_*`` and the final report for the evidence.
"""

import unittest

from semver import compare, satisfies


class VersionValidityTests(unittest.TestCase):
    INVALID = [
        # partials and bare majors are not versions
        ("1.2", "*"),
        ("1", "*"),
        # leading zeros in any numeric component
        ("01.2.3", "*"),
        ("1.02.3", "*"),
        ("1.2.03", "*"),
        # leading zeros in numeric prerelease identifiers
        ("1.2.3-01", "*"),
        ("1.2.3-alpha.01", "*"),
        # structural garbage
        ("1.2.3.4", "*"),
        ("1.2.3-", "*"),
        ("1.2.3-alpha..1", "*"),
        ("1.2.3-alpha_beta", "*"),
        ("1. 2.3", "*"),
        # uppercase v and '=' are not part of a version
        ("V1.2.3", "*"),
        ("=1.2.3", "*"),
        # build metadata must be dot-separated [0-9A-Za-z-]+
        ("1.2.3+", "*"),
        ("1.2.3+b..c", "*"),
        ("1.2.3+a+b", "*"),
        # non-ASCII identifiers
        ("1.2.3-α", "*"),
        ("١.٢.٣", "*"),  # unicode digits must not pass
        # components above MAX_SAFE_INTEGER
        ("9007199254740992.0.0", "*"),
    ]

    def test_invalid_versions_match_nothing(self):
        for version, rng in self.INVALID:
            with self.subTest(version=version):
                self.assertFalse(satisfies(version, rng))

    def test_valid_shapes(self):
        self.assertTrue(satisfies(" 1.2.3 ", "^1.2.3"))  # JS-trim-like trim
        self.assertTrue(satisfies("1.2.3\t", "^1.2.3"))
        self.assertTrue(satisfies("v1.2.3", "^1.2.3"))  # single lowercase v
        self.assertTrue(satisfies("1.2.3+b", "*"))
        self.assertTrue(satisfies("1.2.3+001", "*"))  # leading zeros OK in build
        self.assertTrue(satisfies("9007199254740991.0.0", "*"))

    def test_prerelease_only_tag_zero_is_valid_but_gated(self):
        # "1.2.3-0" parses fine; `*` simply never matches a prerelease.
        self.assertFalse(satisfies("1.2.3-0", "*"))


class RangeBasicsTests(unittest.TestCase):
    def test_empty_and_wildcard_ranges_match_releases_only(self):
        self.assertTrue(satisfies("1.2.3", ""))
        self.assertTrue(satisfies("0.0.0", ""))
        self.assertFalse(satisfies("1.2.3-beta", ""))
        self.assertFalse(satisfies("1.2.3-beta", "*"))
        self.assertFalse(satisfies("1.2.3-alpha", "x"))
        self.assertTrue(satisfies("1.2.3", "X"))

    def test_x_ranges(self):
        self.assertTrue(satisfies("1.9.9", "1"))
        self.assertFalse(satisfies("2.0.0", "1"))
        self.assertTrue(satisfies("1.2.9", "1.2"))
        self.assertFalse(satisfies("1.3.0", "1.2"))
        self.assertFalse(satisfies("1.3.0-beta", "1.2"))  # prerelease gate
        self.assertFalse(satisfies("1.2", "1.2"))  # "1.2" is not a version
        self.assertFalse(satisfies("1.2.3-beta", "1.2.3"))
        self.assertTrue(satisfies("1.2.3+build", "1.2.3"))  # build ignored

    def test_caret(self):
        self.assertFalse(satisfies("0.0.4", "^0.0.3"))
        self.assertFalse(satisfies("0.3.0", "^0.2.3"))
        self.assertTrue(satisfies("1.9.9", "^1.2.x"))
        self.assertFalse(satisfies("2.0.0", "^1.2.x"))

    def test_hyphen_ranges(self):
        self.assertTrue(satisfies("2.3.9", "1.2.3 - 2.3"))
        self.assertFalse(satisfies("2.4.0", "1.2.3 - 2.3"))
        self.assertTrue(satisfies("2.9.9", "1.2.3 - 2"))
        self.assertFalse(satisfies("3.0.0", "1.2.3 - 2"))
        self.assertFalse(satisfies("1.1.9", "1.2 - 2.3.4"))
        self.assertTrue(satisfies("1.2.0", "1.2 - 2.3.4"))

    def test_exact_and_spaced_operators(self):
        self.assertTrue(satisfies("1.2.3", "=1.2.3"))
        self.assertTrue(satisfies("1.2.3", "= 1.2.3"))
        self.assertTrue(satisfies("1.2.3", "=v1.2.3"))
        self.assertFalse(satisfies("1.2.4", "=1.2.3"))
        self.assertFalse(satisfies("1.2.3", ">1.2.3"))
        self.assertTrue(satisfies("1.2.4", ">1.2.3"))
        self.assertFalse(satisfies("1.2.3", "> 1.2.3"))
        self.assertTrue(satisfies("1.2.5", "~ 1.2.3"))
        self.assertTrue(satisfies("1.2.5", "^ 1.2.3"))

    def test_comparator_sets(self):
        self.assertTrue(satisfies("1.5.0", ">=1.2.3  <2.0.0"))
        self.assertTrue(satisfies("1.5.0", ">=1.2.3 <2.0.0"))
        # dangling operator or glued comparators make the whole range invalid
        self.assertFalse(satisfies("1.2.3", ">=1.2.3 <"))
        self.assertFalse(satisfies("1.2.3", ">=1.2.3 <="))
        self.assertFalse(satisfies("1.5.0", ">=1.2.3<2.0.0"))
        # whitespace after an operator is merged; the separator before it is
        # not, so a bare version stays an exact `=` comparator in a set
        # (node-semver fixtures: ['1.2.3 >=1.2.1', '1.2.3'] -> true)
        self.assertTrue(satisfies("1.2.3", "1.2.3 >= 1.2.1"))
        self.assertTrue(satisfies("1.2.3", "~1.2.1 1.2.3"))
        self.assertFalse(satisfies("1.0.1", "1.0.0"))

    def test_or_branches(self):
        self.assertTrue(satisfies("9.9.9", "1.2.3 ||"))  # empty branch is `*`
        self.assertFalse(satisfies("1.2.3", "1.2.3 || nope"))  # poisons all
        self.assertFalse(satisfies("1.2.3-1", "1.2.3-01"))  # invalid range version
        self.assertFalse(satisfies("1.2.3", "V1.2.3"))  # uppercase v in range


class PrereleaseGateTests(unittest.TestCase):
    def test_gate(self):
        cases = [
            ("1.2.3-beta.2", ">=1.2.3-beta.1", True),
            ("1.3.0-beta", ">=1.2.3-alpha", False),  # tuple mismatch
            ("1.2.4-beta", ">=1.2.3", False),  # no prerelease comparator
            ("1.2.3-alpha", "*", False),
            ("1.2.3-beta", "1.2.x", False),
            ("1.2.3-beta", "^1.2.0", False),
            ("1.2.3", ">=1.2.3-beta", True),  # releases never gated
            ("1.2.3-beta", ">=1.2.3-beta <1.2.4", True),
            ("1.2.3-beta", "1.2.3 - 2.3", False),
            ("2.3.9-beta", "1.2.3 - 2.3", False),  # upper is 2.4.0-0, tuple differs
            ("1.2.3-alpha.3", "^1.2.3-alpha.2", True),
            ("1.2.3-alpha", ">=1.2.3-alpha.2", False),
            ("1.2.3-beta", "1.2.3-beta || 2.0.0", True),
        ]
        for version, rng, expected in cases:
            with self.subTest(version=version, range=rng):
                self.assertEqual(satisfies(version, rng), expected)

    def test_gate_via_minus_zero_upper_bound(self):
        # `-0` upper bounds exclude ALL prereleases of their tuple (numeric id
        # "0" compares below any alphanumeric tag), so they never enable the
        # prerelease gate.
        self.assertFalse(satisfies("2.0.0-alpha", "1.x"))
        self.assertFalse(satisfies("2.0.0-alpha", "^1.2.3"))
        self.assertFalse(satisfies("1.2.4-alpha", "1.2.x"))
        self.assertFalse(satisfies("1.2.3-beta", ">=1.0.0"))  # gated, not the bound

    def test_exact_match_on_the_zero_prerelease(self):
        self.assertTrue(satisfies("1.2.3-0", "1.2.3-0"))
        self.assertTrue(satisfies("1.2.3-0", ">=1.2.3-0"))
        # tag "1" > "0" numerically, and the gate tuple (1,2,3) matches
        self.assertTrue(satisfies("1.2.3-1", ">=1.2.3-0"))
        self.assertFalse(satisfies("1.2.3-0", ">=1.2.3-1"))

    def test_reported_deviation_bare_version_in_set(self):
        # The merged challenge case list says satisfies("1.5.0",
        # "1.2.3\n<2.0.0") -> True, but node-semver treats a bare version as an
        # exact `=` comparator (node's own fixtures:
        # ['1.0.0', '1.0.1'] -> not satisfied; ['~1.2.1 1.2.3', '1.2.3'] ->
        # satisfied).  Here the `=1.2.3` comparator rejects 1.5.0, so the
        # answer is False.  Encoded node-faithfully; deviation reported to the
        # orchestrator.
        self.assertFalse(satisfies("1.5.0", "1.2.3\n<2.0.0"))

    def test_tilde_alias_arrow(self):
        # node accepts `~>` as a tilde alias in strict mode
        # (fixtures: ['~>3.2.1', '3.2.2'] -> true, no loose option).
        self.assertTrue(satisfies("1.2.3", "~>1.2.3"))
        self.assertTrue(satisfies("1.2.9", "~>1.2.3"))
        self.assertFalse(satisfies("1.3.0", "~>1.2.3"))
        self.assertTrue(satisfies("1.2.3", "~> 1.2.3"))

    def test_hyphen_upper_bound_keeps_prerelease(self):
        # node fixture: ['1.2.3-pre+asdf - 2.4.3-pre+asdf', '2.4.3-alpha'] -> true
        self.assertTrue(satisfies("2.4.3-alpha", "1.2.3-pre.2 - 2.4.3-pre"))
        # build metadata on hyphen ends is parsed then ignored
        self.assertTrue(satisfies("2.4.3", "1.2.3+b - 2.4.3+c"))
        self.assertFalse(satisfies("2.4.3-a", "1.2.3+b - 2.4.3+c"))

    def test_caret_prerelease_ladder(self):
        # node fixtures: ['^0.0.1-alpha', '0.0.1-beta'] and
        # ['^0.1.1-alpha', '0.1.1-beta'] -> true
        self.assertTrue(satisfies("0.0.1-beta", "^0.0.1-alpha"))
        self.assertTrue(satisfies("0.1.1-beta", "^0.1.1-alpha"))
        self.assertTrue(satisfies("1.2.3-pre", "^1.2.3-alpha"))
        self.assertFalse(satisfies("1.2.0-pre", "^1.2"))  # bound is a release

    def test_gate_release_comparator(self):
        # node fixtures: ['1.x', '1.2.0-a'] -> not satisfied, etc.
        self.assertFalse(satisfies("1.2.0-a", "1.x"))
        self.assertFalse(satisfies("1.0.0-a", "1.x"))
        self.assertFalse(satisfies("1.2.0-a", "1.1.x"))

    def test_reported_deviation_beta_vs_zero(self):
        # The merged challenge case list says
        # satisfies("1.2.3-beta", "1.2.3-0") -> True, but in node-semver a bare
        # version is an `=` comparator and 1.2.3-beta != 1.2.3-0 (numeric id
        # "0" < alphanumeric "beta"), so the comparator fails and the answer is
        # False. Encoded node-faithfully; deviation reported to the orchestrator.
        self.assertFalse(satisfies("1.2.3-beta", "1.2.3-0"))
        # The gate behaviour the case was probably aiming for does hold:
        self.assertTrue(satisfies("1.2.3-beta", ">=1.2.3-0"))


class PartialComparatorTests(unittest.TestCase):
    def test_partial_operators(self):
        cases = [
            # >1.2 -> >=1.3.0
            ("1.3.0", ">1.2", True),
            ("1.2.9", ">1.2", False),
            ("1.2.0", ">1.2", False),
            # <=1.2 -> <1.3.0-0
            ("1.2.0", "<=1.2", True),
            ("1.2.9", "<=1.2", True),
            ("1.3.0", "<=1.2", False),
            ("1.2.0-beta", "<=1.2", False),  # gate: no prerelease comparator
            # <1.2 -> <1.2.0-0
            ("1.1.9", "<1.2", True),
            ("1.2.0", "<1.2", False),
            # >1 -> >=2.0.0
            ("2.0.0", ">1", True),
            ("1.9.9", ">1", False),
            # >=x / <=x / =x are `*`; >x / <x match nothing
            ("1.2.3", ">=x", True),
            ("1.2.3", "<=x", True),
            ("1.2.3", "=x", True),
            ("1.2.3", ">x", False),
            ("1.2.3", "<x", False),
        ]
        for version, rng, expected in cases:
            with self.subTest(version=version, range=rng):
                self.assertEqual(satisfies(version, rng), expected)

    def test_bare_partials(self):
        cases = [
            ("1.0.0", "1.x", True),
            ("1.2.3", "1.x", True),
            ("1.2.3", "1.*", True),
            ("2.0.0", "1.x", False),
            ("1.2.3", "1.2.x", True),
            ("1.2.3", "1.2.*", True),
            ("1.3.0", "1.2.x", False),
            ("1.2.3", "  ", True),  # whitespace-only range is `*`
            ("1.2.3-beta", "  ", False),
        ]
        for version, rng, expected in cases:
            with self.subTest(version=version, range=rng):
                self.assertEqual(satisfies(version, rng), expected)

    def test_tilde(self):
        cases = [
            ("1.2.3", "~1.2.3", True),
            ("1.2.9", "~1.2", True),
            ("1.3.0", "~1.2", False),
            ("1.0.0", "~1", True),
            ("2.0.0", "~1", False),
            ("0.9.9", "~0.x", True),
            ("1.0.0", "~0.x", False),
        ]
        for version, rng, expected in cases:
            with self.subTest(version=version, range=rng):
                self.assertEqual(satisfies(version, rng), expected)

    def test_caret_zero_majors(self):
        cases = [
            ("0.0.3", "^0.0.3", True),
            ("0.0.4", "^0.0.3", False),
            ("1.0.0", "^0.x", False),
            ("0.1.0", "^0.x", True),
            ("1.0.0", "^0.0.x", False),
            ("0.0.5", "^0.0.x", True),
            ("0.1.0", "^0.0.x", False),
            ("1.3.0", "^1.2", True),
            ("2.0.0", "^1.2", False),
            ("1.2.3", "^0.0.3", False),
        ]
        for version, rng, expected in cases:
            with self.subTest(version=version, range=rng):
                self.assertEqual(satisfies(version, rng), expected)

    def test_prerelease_lower_bounds(self):
        self.assertTrue(satisfies("1.2.3", ">=1.2.3 <2.0.0-0"))
        self.assertFalse(satisfies("2.0.0-alpha", ">=1.2.3 <2.0.0-0"))  # gated


class CompareTests(unittest.TestCase):
    CASES = [
        ("1.0.0-alpha", "1.0.0", -1),
        ("1.0.0", "1.0.0-alpha", 1),
        ("1.0.0-1", "1.0.0", -1),
        ("1.0.0-alpha.1", "1.0.0-alpha.beta", -1),  # numeric < alphanumeric
        ("1.0.0-alpha.beta", "1.0.0-alpha.1", 1),
        ("1.0.0-alpha", "1.0.0-alpha.1", -1),  # shorter prefix loses
        ("1.0.0-alpha.1", "1.0.0-alpha.1.0", -1),
        ("1.0.0-alpha.9", "1.0.0-alpha.10", -1),  # numeric, not ASCII
        ("1.0.0-beta.11", "1.0.0-rc.1", -1),
        ("1.0.0-Alpha", "1.0.0-alpha", -1),  # ASCII, case-sensitive
        ("1.0.0+build", "1.0.0", 0),  # build metadata never participates
        ("1.0.0+build.1", "1.0.0+build.2", 0),
        ("1.0.0+build", "1.0.1", -1),
        ("v1.2.3", "1.2.3", 0),
        (" 1.2.3 ", "1.2.3", 0),
        ("1.2.3", "1.2.3\n\n", 0),
        ("1.2.3", "1.10.0", -1),  # numeric comparison of fields
        ("1.0.0", "1.0.0", 0),
        ("9007199254740991.0.0", "9007199254740990.0.0", 1),
    ]

    def test_cases(self):
        for a, b, expected in self.CASES:
            with self.subTest(a=a, b=b):
                self.assertEqual(compare(a, b), expected)

    def test_reported_deviation_alpha_hyphen_vs_dot(self):
        # The merged challenge case list says compare("1.0.0-alpha-1",
        # "1.0.0-alpha.1") -> -1, but node-semver (and semver.org rule 11.4)
        # compares alphanumeric identifiers lexically in ASCII order, where
        # "alpha-1" > "alpha" ("alpha" is a prefix), so node returns 1.
        # Encoded node-faithfully; deviation reported to the orchestrator.
        self.assertEqual(compare("1.0.0-alpha-1", "1.0.0-alpha.1"), 1)

    def test_invalid_versions_raise_value_error(self):
        pairs = [
            ("1.2", "1.2.3"),
            ("01.2.3", "1.2.3"),
            ("1.2.3-01", "1.2.3-1"),
            ("1.2.3", "9007199254740992.0.0"),
            ("V1.2.3", "1.2.3"),
            ("=1.2.3", "1.2.3"),
            ("v 1.2.3", "1.2.3"),  # internal whitespace
            ("1.2.3+b+1", "1.2.3"),  # '+' inside build
            ("1.2.3", ""),
        ]
        for a, b in pairs:
            with self.subTest(a=a, b=b):
                with self.assertRaises(ValueError):
                    compare(a, b)

    def test_prerelease_ordering_chain(self):
        chain = [
            "1.0.0-alpha",
            "1.0.0-alpha.1",
            "1.0.0-alpha.beta",
            "1.0.0-beta",
            "1.0.0-beta.2",
            "1.0.0-beta.11",
            "1.0.0-rc.1",
            "1.0.0",
        ]
        for first, second in zip(chain, chain[1:]):
            with self.subTest(first=first, second=second):
                self.assertEqual(compare(first, second), -1)
                self.assertEqual(compare(second, first), 1)


class RobustnessTests(unittest.TestCase):
    def test_satisfies_never_raises(self):
        garbage = [
            None,
            123,
            [],
            {},
            "",
            " ",
            "not a range",
            ">=1.2.3 <",
            "1.2.3 ||",
            "1.2.3 || nope",
            "x" * 300,
        ]
        for version, rng in [("1.2.3", g) for g in garbage] + [(g, "1.2.3") for g in garbage]:
            with self.subTest(version=version, range=rng):
                result = satisfies(version, rng)
                self.assertIsInstance(result, bool)


class DivergenceRegressionTests(unittest.TestCase):
    """Regression tests for the three reviewer-confirmed divergences from
    node-semver 7.x (strict operand grammar, ANY-branch collapse, and the
    MAX_SAFE_INTEGER cap on computed bounds)."""

    def test_d1_strict_operand_grammar(self):
        # node's COMPARATOR regex is `^((?:<|>)?=?)\s*(FULLPLAIN)$|^$`:
        # after the operator, a FULL version admits only `v?` — no `=`.
        # The `[v=\s]*` leniency of XRANGEPLAIN applies only to partials.
        cases = [
            ("1.2.3", "==1.2.3", False),
            ("1.2.3", "= =1.2.3", False),
            ("1.2.3", ">= =1.2.3", False),
            ("1.2.3", "v=1.2.3", False),
            ("1.2.3", "vv1.2.3", False),
            ("1.2.3", "=1.2.3 - 2.0.0", False),  # `=` before hyphen lower end
            ("2.0.0", "1.2.3 - =2.0.0", False),  # `=` in hyphen upper end
            # kept valid: single `v`/`=` handling per node
            ("1.2.3", "=1.2.3", True),
            ("1.2.3", "= 1.2.3", True),
            ("1.2.3", "=v1.2.3", True),
            ("v1.2.3", "^1.2.3", True),
            ("1.2.5", "~ =1.2.3", True),
            ("1.2.5", "~> =1.2.3", True),
        ]
        for version, rng, expected in cases:
            with self.subTest(version=version, range=rng):
                self.assertEqual(satisfies(version, rng), expected)

    def test_d2_any_branch_collapses_range(self):
        # node Range constructor: a lone-ANY comparator set collapses the
        # WHOLE range to that one ANY set, dropping every other `||` branch
        # (only observable for prerelease versions, since ANY never enables
        # the prerelease gate).
        cases = [
            ("1.2.3-beta", "* || 1.2.3-beta", False),
            ("1.2.3-beta", "|| 1.2.3-beta", False),
            ("1.2.3-beta", ">=0.0.0 || 1.2.3-beta", False),  # replaceGTE0
            ("1.2.3-beta", "* || >=1.2.3-0", False),
            ("1.2.3-beta", "1.2.3-beta || *", False),
            # no ANY branch -> no collapse
            ("1.2.3-beta", "1.2.3-beta || 2.0.0", True),
            ("1.2.3", "*", True),
            ("9.9.9", "1.2.3 ||", True),
            ("1.2.3", "1.2.3 || nope", False),  # invalid branch still poisons
        ]
        for version, rng, expected in cases:
            with self.subTest(version=version, range=rng):
                self.assertEqual(satisfies(version, rng), expected)

    def test_d3_computed_bounds_capped_at_max_safe_integer(self):
        # node re-parses EXPANDED comparator bounds through the strict SemVer
        # parser, so a computed bound (major+1/minor+1/patch+1) above
        # MAX_SAFE_INTEGER invalidates the whole range.
        cases = [
            ("9007199254740991.5.0", "^9007199254740991", False),
            ("9007199254740991.5.0", "~9007199254740991", False),
            ("9007199254740991.0.0", "<=9007199254740991", False),
            ("0.9007199254740991.0", "~0.9007199254740991", False),
            # bare full version: no computed bound -> stays valid
            ("9007199254740991.0.0", "9007199254740991.0.0", True),
        ]
        for version, rng, expected in cases:
            with self.subTest(version=version, range=rng):
                self.assertEqual(satisfies(version, rng), expected)


if __name__ == "__main__":
    unittest.main()
