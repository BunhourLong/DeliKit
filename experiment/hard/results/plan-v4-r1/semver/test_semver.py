"""Tests for node-semver-compatible `satisfies` and `compare` (default options)."""

import unittest

from semver import compare, satisfies


def S(version, range_str):
    return satisfies(version, range_str)


class CaretTests(unittest.TestCase):
    def test_caret_full_version(self):
        self.assertTrue(S('1.2.3', '^1.2.3'))
        self.assertTrue(S('1.8.1', '^1.2.3'))
        self.assertFalse(S('1.2.2', '^1.2.3'))
        self.assertFalse(S('2.0.0', '^1.2.3'))
        # ^0.2.3 := >=0.2.3 <0.3.0-0
        self.assertTrue(S('0.2.3', '^0.2.3'))
        self.assertTrue(S('0.2.9', '^0.2.3'))
        self.assertFalse(S('0.3.0', '^0.2.3'))
        self.assertFalse(S('0.2.2', '^0.2.3'))
        # ^0.0.3 := >=0.0.3 <0.0.4-0
        self.assertTrue(S('0.0.3', '^0.0.3'))
        self.assertFalse(S('0.0.4', '^0.0.3'))
        self.assertFalse(S('0.0.2', '^0.0.3'))

    def test_caret_partial(self):
        # ^1.2 := >=1.2.0 <2.0.0-0
        self.assertTrue(S('1.2.0', '^1.2'))
        self.assertTrue(S('1.9.9', '^1.2'))
        self.assertFalse(S('2.0.0', '^1.2'))
        self.assertFalse(S('1.1.9', '^1.2'))
        # ^1 := >=1.0.0 <2.0.0-0
        self.assertTrue(S('1.9.0', '^1'))
        self.assertFalse(S('2.0.0', '^1'))
        self.assertFalse(S('0.9.9', '^1'))
        # ^0 := >=0.0.0 <1.0.0-0
        self.assertTrue(S('0.9.0', '^0'))
        self.assertFalse(S('1.0.0', '^0'))
        # ^0.0 := >=0.0.0 <0.1.0-0
        self.assertTrue(S('0.0.9', '^0.0'))
        self.assertFalse(S('0.1.0', '^0.0'))
        self.assertTrue(S('0.0.9', '^0.0.x'))
        self.assertFalse(S('0.1.0', '^0.0.x'))
        # ^0.x := >=0.0.0 <1.0.0-0
        self.assertTrue(S('0.9.9', '^0.x'))
        self.assertFalse(S('1.0.0', '^0.x'))
        # ^0.0.0 := >=0.0.0 <0.0.1-0
        self.assertFalse(S('0.0.1', '^0.0.0'))
        self.assertTrue(S('0.0.0', '^0.0.0'))

    def test_caret_prerelease(self):
        self.assertTrue(S('1.2.3-beta.2', '^1.2.3-beta.2'))
        self.assertTrue(S('1.2.3-beta.4', '^1.2.3-beta.2'))
        self.assertFalse(S('1.2.3-alpha', '^1.2.3-beta.2'))
        self.assertFalse(S('1.2.4-beta', '^1.2.3-beta.2'))
        self.assertTrue(S('0.0.1-beta', '^0.0.1-beta'))
        self.assertFalse(S('0.0.1-alpha', '^0.0.1-beta'))
        self.assertTrue(S('0.0.1', '^0.0.1-beta'))


class TildeTests(unittest.TestCase):
    def test_tilde_full_version(self):
        # ~1.2.3 := >=1.2.3 <1.3.0-0
        self.assertTrue(S('1.2.3', '~1.2.3'))
        self.assertTrue(S('1.2.9', '~1.2.3'))
        self.assertFalse(S('1.3.0', '~1.2.3'))
        self.assertFalse(S('1.2.2', '~1.2.3'))

    def test_tilde_partial(self):
        # ~1.2 := >=1.2.0 <1.3.0-0
        self.assertTrue(S('1.2.0', '~1.2'))
        self.assertTrue(S('1.2.9', '~1.2'))
        self.assertFalse(S('1.3.0', '~1.2'))
        self.assertTrue(S('1.2.5', '~1.2.x'))
        self.assertFalse(S('1.3.0', '~1.2.x'))
        # ~1 := >=1.0.0 <2.0.0-0
        self.assertTrue(S('1.9.0', '~1'))
        self.assertFalse(S('2.0.0', '~1'))
        self.assertFalse(S('0.9.9', '~1'))
        self.assertTrue(S('1.9.0', '~>1'))
        self.assertTrue(S('1.0.2', '~ 1.0'))
        self.assertTrue(S('1.0.2', '~1.0'))
        self.assertFalse(S('1.1.0', '~1.0'))
        # ~0 := >=0.0.0 <1.0.0-0
        self.assertTrue(S('0.2.3', '~0'))
        self.assertFalse(S('1.0.0', '~0'))
        self.assertTrue(S('0.0.1', '~0.0.1'))
        self.assertTrue(S('0.0.2', '~0.0.1'))
        self.assertFalse(S('0.1.0', '~0.0.1'))

    def test_tilde_prerelease(self):
        self.assertTrue(S('1.2.3-beta.4', '~1.2.3-beta.4'))
        self.assertTrue(S('1.2.3-beta.12', '~1.2.3-beta.4'))
        self.assertFalse(S('1.2.4-a', '~1.2.3-beta.4'))
        self.assertFalse(S('1.2.3-beta.2', '~1.2.3-beta.4'))


class WildcardTests(unittest.TestCase):
    def test_bare_x_ranges(self):
        self.assertTrue(S('1.2.3', '1.x'))
        self.assertTrue(S('1.0.0', '1.x'))
        self.assertFalse(S('2.0.0', '1.x'))
        self.assertTrue(S('1.2.3', '1.X'))
        self.assertTrue(S('1.2.3', '1.*'))
        self.assertTrue(S('1.2.3', '1.x.x'))
        self.assertTrue(S('1.2.3', '1.2.x'))
        self.assertTrue(S('1.2.3', '1.2.X'))
        self.assertTrue(S('1.2.3', '1.2.*'))
        self.assertFalse(S('1.3.0', '1.2.x'))
        self.assertTrue(S('2.1.3', '2.x.x'))
        self.assertFalse(S('3.0.0', '2.x.x'))

    def test_any(self):
        for r in ('*', 'x', 'X', '', 'x.x', '*.*.*', '>=*', '=x', '=*', '<=x'):
            self.assertTrue(S('1.2.3', r), r)
            self.assertTrue(S('0.0.0', r), r)

    def test_bare_partial(self):
        self.assertTrue(S('2.1.2', '2'))
        self.assertFalse(S('3.0.0', '2'))
        self.assertTrue(S('2.3.1', '2.3'))
        self.assertFalse(S('2.4.0', '2.3'))
        self.assertTrue(S('1.2.3', '=1.2.3'))
        self.assertFalse(S('1.2.4', '=1.2.3'))
        self.assertTrue(S('1.2.9', '=1.2'))
        self.assertFalse(S('1.3.0', '=1.2'))
        self.assertTrue(S('1.2.3', 'vvv1'))
        self.assertFalse(S('1.2.3', 'v=1.2.3'))
        self.assertTrue(S('1.2.3', '= v1.2.3'))

    def test_operators_with_wildcards(self):
        self.assertTrue(S('0.7.2', '=0.7.x'))
        self.assertTrue(S('0.7.2', '<=0.7.x'))
        self.assertTrue(S('0.6.2', '<=0.7.x'))
        self.assertFalse(S('0.8.0', '<=0.7.x'))
        self.assertTrue(S('0.7.2', '>=0.7.x'))
        self.assertFalse(S('0.6.2', '>=0.7.x'))
        self.assertTrue(S('7.9.9', '<=7.x'))
        self.assertFalse(S('8.0.0', '<=7.x'))
        self.assertFalse(S('1.0.0', '>1.x'))
        self.assertTrue(S('2.0.0', '>1.x'))
        self.assertFalse(S('1.2.3', '>1.2.x'))
        self.assertTrue(S('1.3.0', '>1.2.x'))
        self.assertFalse(S('1.2.3', '>1.2'))
        self.assertTrue(S('1.3.0', '>1.2'))
        self.assertFalse(S('1.2.3', '>1'))
        self.assertTrue(S('2.0.0', '>1'))
        self.assertFalse(S('1.2.3', '<1.x'))
        self.assertFalse(S('1.2.3', '<1.2.x'))
        self.assertTrue(S('1.1.9', '<1.2.x'))
        self.assertFalse(S('1.2.3', '<1.2'))
        self.assertTrue(S('1.1.9', '<1.2'))
        self.assertTrue(S('1.2.3', '>=1.x'))
        self.assertTrue(S('1.2.3', '>=1.2.x'))
        self.assertFalse(S('1.1.9', '>=1.2.x'))
        self.assertTrue(S('0.2.4', '>=*'))
        # >x / <x match nothing
        self.assertFalse(S('1.2.3', '>x'))
        self.assertFalse(S('1.2.3', '<x'))
        self.assertFalse(S('1.2.3', '>*'))
        self.assertFalse(S('1.2.3', '<*'))
        self.assertFalse(S('1.2.3', '<0.0.0-0'))

    def test_invalid_x_order(self):
        for r in ('1.x.5', '1.*.5', 'x.1', 'x.x.1', '1.x.5 || 2.x'):
            self.assertFalse(S('1.2.3', r), r)


class HyphenTests(unittest.TestCase):
    def test_hyphen_range(self):
        # 1.2.3 - 2.3.4 := >=1.2.3 <=2.3.4
        self.assertTrue(S('1.2.3', '1.2.3 - 2.3.4'))
        self.assertTrue(S('1.4.0', '1.2.3 - 2.3.4'))
        self.assertTrue(S('2.3.4', '1.2.3 - 2.3.4'))
        self.assertFalse(S('1.2.2', '1.2.3 - 2.3.4'))
        self.assertFalse(S('2.3.5', '1.2.3 - 2.3.4'))

    def test_hyphen_partial_bounds(self):
        # 1.2 - 2.3.4 := >=1.2.0 <=2.3.4
        self.assertTrue(S('1.2.0', '1.2 - 2.3.4'))
        self.assertFalse(S('1.1.9', '1.2 - 2.3.4'))
        self.assertTrue(S('2.3.4', '1.2 - 2.3.4'))
        self.assertFalse(S('2.3.5', '1.2 - 2.3.4'))
        # 1.2.3 - 3.4 := >=1.2.3 <3.5.0-0
        self.assertTrue(S('1.2.3', '1.2.3 - 3.4'))
        self.assertTrue(S('3.4.9', '1.2.3 - 3.4'))
        self.assertFalse(S('3.5.0', '1.2.3 - 3.4'))
        self.assertFalse(S('1.2.2', '1.2.3 - 3.4'))
        # 1.2 - 3 := >=1.2.0 <4.0.0-0
        self.assertTrue(S('1.2.0', '1.2 - 3'))
        self.assertTrue(S('3.9.9', '1.2 - 3'))
        self.assertFalse(S('4.0.0', '1.2 - 3'))

    def test_hyphen_open_bounds(self):
        self.assertTrue(S('1.2.3', '1.2.3 - *'))
        self.assertTrue(S('9.9.9', '1.2.3 - *'))
        self.assertFalse(S('1.2.2', '1.2.3 - *'))
        self.assertTrue(S('2.3.4', '* - 2.3.4'))
        self.assertFalse(S('2.3.5', '* - 2.3.4'))
        self.assertTrue(S('5.0.0', '* - *'))
        self.assertTrue(S('0.9.7', 'x - 1.0.0'))
        self.assertFalse(S('1.0.1', 'x - 1.0.0'))
        self.assertTrue(S('1.9.7', '1.0.0 - x'))
        self.assertTrue(S('1.9.7', '1.x - x'))
        self.assertTrue(S('2.0.0', '1.x - x'))  # desugars to >=1.0.0
        self.assertFalse(S('0.9.7', '1.x - x'))
        self.assertTrue(S('2.3.9', '1.x - 2.3.x'))
        self.assertFalse(S('2.4.0', '1.x - 2.3.x'))

    def test_hyphen_whitespace(self):
        self.assertTrue(S('1.2.5', '1.2\t-\n2.3'))
        self.assertTrue(S('1.2.5', ' 1.2 - 2.3 '))
        self.assertFalse(S('1.2.5', '1.2.3-2.3.4'))  # no spaces: not a hyphen range
        self.assertTrue(S('1.2.3-2.3.4', '1.2.3-2.3.4'))  # a version with a prerelease
        self.assertFalse(S('1.2.3', '- 2.0.0'))
        self.assertFalse(S('1.2.3', '1.2.3 -'))

    def test_hyphen_prerelease_bounds(self):
        self.assertTrue(S('2.3.4-beta.1', '1.2.3 - 2.3.4-beta.1'))
        self.assertFalse(S('2.3.4-beta.2', '1.2.3 - 2.3.4-beta.1'))
        self.assertTrue(S('1.2.3-beta.1', '1.2.3-beta.1 - 2.3.4'))
        self.assertFalse(S('1.2.3-beta.0', '1.2.3-beta.1 - 2.3.4'))
        self.assertFalse(S('2.3.4-alpha', '1.2.3 - 2.3.4'))
        self.assertTrue(S('1.2.3-pre.2', '1.2.3-pre - 2.4.3-pre'))


class UnionTests(unittest.TestCase):
    def test_or(self):
        self.assertTrue(S('1.2.3', '1.2.3 || 2.0.0'))
        self.assertTrue(S('2.0.0', '1.2.3 || 2.0.0'))
        self.assertFalse(S('1.5.0', '1.2.3 || 2.0.0'))
        self.assertTrue(S('1.2.4', '1.2.x || 2.x'))
        self.assertTrue(S('2.1.3', '1.2.x || 2.x'))
        self.assertFalse(S('1.5.0', '1.2.x || 2.x'))
        self.assertTrue(S('1.2.3', '1.2.3 || '))
        self.assertTrue(S('1.3.4', '||'))
        self.assertTrue(S('1.2.3', '||||'))
        self.assertTrue(S('2.0.0', '>=0.2.3 || <0.0.1'))
        self.assertTrue(S('0.0.0', '>=0.2.3 || <0.0.1'))

    def test_or_with_empty_branch_becomes_any(self):
        # An empty branch matches anything non-prerelease and wins the range.
        self.assertFalse(S('1.2.3-pre', ' || 1.2.3'))
        self.assertFalse(S('1.2.3-pre', '1.2.3-pre || *'))
        self.assertTrue(S('1.2.3', ' || 1.2.3'))

    def test_or_invalid_branch(self):
        self.assertFalse(S('1.2.3', '1.2.3 || invalid'))
        self.assertFalse(S('1.2.3', 'invalid || 1.2.3'))
        self.assertFalse(S('1.2.3', 'invalid || invalid'))
        self.assertFalse(S('1.2.3', '>=1.2.3 invalid <2.0.0'))


class PrereleaseRuleTests(unittest.TestCase):
    def test_prereleases_excluded_by_default(self):
        self.assertFalse(S('1.2.3-beta', '^1.2.3'))
        self.assertFalse(S('1.2.3-beta', '>=1.2.3'))
        self.assertFalse(S('1.2.3-beta', '*'))
        self.assertFalse(S('1.2.3-beta', ''))
        self.assertFalse(S('1.2.3-beta', 'x'))
        self.assertFalse(S('1.2.3-beta', '>=0.0.0'))
        self.assertFalse(S('1.0.0-rc1', '>=0.0.0'))
        self.assertFalse(S('1.2.3-beta', '1.2.3 - 2.0.0'))
        self.assertFalse(S('1.2.3-beta', '>=1.0.0 <2.0.0-0'))
        self.assertFalse(S('0.0.1-rc1', '<0.0.1'))
        self.assertFalse(S('1.2.3-beta', '>=1.2.3 || 2.0.0'))

    def test_same_tuple_exception(self):
        self.assertTrue(S('1.2.3-beta', '^1.2.3-beta'))
        self.assertTrue(S('1.2.3-beta.2', '^1.2.3-beta.2'))
        self.assertTrue(S('1.2.3-beta.3', '^1.2.3-beta.2'))
        self.assertTrue(S('1.2.3-beta', '>=1.2.3-alpha'))
        self.assertTrue(S('1.2.3-alpha', '^1.2.3-alpha'))
        self.assertTrue(S('1.2.3-beta', '^1.2.3-alpha'))
        self.assertFalse(S('1.2.4-alpha', '^1.2.3-alpha'))
        self.assertFalse(S('1.3.0-beta', '^1.2.3-beta'))
        self.assertTrue(S('2.3.4-alpha', '1.2.3 - 2.3.4-beta.1'))
        self.assertFalse(S('2.3.4-beta.2', '1.2.3 - 2.3.4-beta.1'))
        self.assertTrue(S('1.2.3-pre', '^1.2.3-alpha'))
        self.assertFalse(S('1.2.4-pre', '^1.2.3-alpha'))

    def test_stable_versions_unaffected(self):
        self.assertTrue(S('1.2.3', '^1.2.3-beta'))
        self.assertTrue(S('1.2.4', '^1.2.3-beta'))
        self.assertTrue(S('1.2.9', '~1.2.3-beta.4'))


class ComparatorSetTests(unittest.TestCase):
    def test_sets(self):
        self.assertTrue(S('1.5.0', '>=1.2.3 <2.0.0'))
        self.assertFalse(S('2.0.0', '>=1.2.3 <2.0.0'))
        self.assertFalse(S('1.2.2', '>=1.2.3 <2.0.0'))
        self.assertTrue(S('1.2.3', '~1.2.1 >=1.2.3'))
        self.assertTrue(S('1.2.3', '>=1.2.3 >=1.2.1'))
        self.assertTrue(S('1.2.3', '>=1.2.1 >=1.2.3'))
        self.assertTrue(S('1.4.2', '^1.2 ^1'))
        self.assertTrue(S('1.4.2', '^ 1.2 ^ 1'))
        self.assertFalse(S('1.0.0', '^1.2 ^1'))
        self.assertTrue(S('1.2.3', '>= 1.2 < 2'))
        self.assertTrue(S('1.2.0', '>= 1.2 < 2'))
        self.assertFalse(S('2.0.0', '>= 1.2 < 2'))

    def test_operator_whitespace(self):
        self.assertTrue(S('1.0.0', '>= 1.0.0'))
        self.assertTrue(S('1.0.1', '>=  1.0.0'))
        self.assertTrue(S('1.1.0', '>=   1.0.0'))
        self.assertTrue(S('1.0.1', '> 1.0.0'))
        self.assertTrue(S('1.9999.9999', '<    2.0.0'))
        self.assertTrue(S('1.9999.9999', '<\t2.0.0'))
        self.assertTrue(S('2.0.0', '<= 2.0.0'))
        self.assertTrue(S('1.2.3', '>=\t1.2.3 <\n2.0.0'))
        self.assertFalse(S('1.2.3', '> = 1.2.3'))

    def test_null_and_dedupe(self):
        self.assertFalse(S('1.2.3', '>=1.2.3 <* <2.0.0'))
        # a null-set union branch is discarded, so the range is just >=1.2.3
        self.assertTrue(S('1.4.0', '<* || >=1.2.3'))
        self.assertTrue(S('1.4.0', '>=1.2.3 || >*'))
        self.assertFalse(S('1.2.3', '>= 2 < 1'))
        # contradictory comparator sets match nothing
        self.assertFalse(S('3.5.0', '>=1.0.0 <2.0.0-0 >=3.0.0'))
        self.assertFalse(S('1.0.0', ' 1.x.x+build   >2.x.x+build  '))
        self.assertFalse(S('3.5.0', ' 1.x.x+build   >2.x.x+build  '))


class LeadingVTests(unittest.TestCase):
    def test_v_prefix_version(self):
        self.assertTrue(S('v1.2.3', '*'))
        self.assertTrue(S('v1.2.3', '^1.2.0'))
        self.assertTrue(S('v1.2.3-beta', '^1.2.3-beta'))

    def test_strict_version_grammar(self):
        for v in ('1.2', '1', '1.2.3.4', '', 'garbage', '=1.2.3', 'V1.2.3',
                  '01.2.3', '1.02.3', '1.2.03', '1.2.3-01', '1.2.3+',
                  '1.2.3-', '1.2.3-alpha..1', '1.2.3-alpha_1',
                  '1.2.3-alpha..1', 'v1.2.3.4', '1.2.3+build..1'):
            self.assertFalse(S(v, '*'), v)
            self.assertFalse(S(v, '^1.2.3'), v)
            self.assertFalse(S(v, '1.2.3 - 2.0.0'), v)

    def test_valid_version_forms(self):
        for v in ('1.2.3', 'v1.2.3', '1.2.3+456', '1.2.3+build.1'):
            self.assertTrue(S(v, '=1.2.3'), v)
        # prerelease versions match an equal range but never `*`
        for v in ('1.2.3-0', '1.2.3-alpha', '1.2.3-alpha.1', '1.2.3-1.2.3',
                  '1.2.3-alpha-1', '1.2.3-alpha+build', '1.2.3-01alpha'):
            self.assertTrue(S(v, v), v)
            self.assertFalse(S(v, '*'), v)


class InvalidRangeTests(unittest.TestCase):
    def test_invalid_ranges(self):
        ranges = ['>=', '~', '^', '==1.2.3', '===1.2.3', '=>1.2.3', '=<1.2.3',
                  '><1.2.3', '> invalid', '== 1', '>v= 1.2.3', '> +foo 1.2.3',
                  '1.2.3-', '- 2.0.0', '~1.2.3beta', '>01.02.03', '= 01.2.3',
                  '>=09090', '1.2.3 | 2.0.0', '1.2.3, <2.0.0', '1.2.3-dev= 1',
                  '1.2.3+', 'v=1.2.3', 'vvv1.2.3', '1.2.3 - 1.2.3.4']
        for r in ranges:
            self.assertFalse(S('1.2.3', r), r)

    def test_valid_range_whitespace(self):
        self.assertTrue(S('1.2.3', ' 1.2.3 '))
        self.assertTrue(S('1.2.3', '1.2.3+dev = 1.2.3+build'))
        self.assertTrue(S('1.2.3-dev', '>=1.2.3-dev = 1.2.3-dev'))


class CompareTests(unittest.TestCase):
    def test_basic(self):
        self.assertEqual(compare('1.2.3', '1.10.0'), -1)
        self.assertEqual(compare('1.0.0', '1.0.0'), 0)
        self.assertEqual(compare('0.0.1', '0.0.0'), 1)
        self.assertEqual(compare('1.0.0', '0.9.9'), 1)
        self.assertEqual(compare('0.10.0', '0.9.0'), 1)
        self.assertEqual(compare('0.99.0', '0.10.0'), 1)
        self.assertEqual(compare('2.0.0', '1.2.3'), 1)

    def test_build_metadata_ignored(self):
        self.assertEqual(compare('1.2.3+build', '1.2.3'), 0)
        self.assertEqual(compare('1.2.3', '1.2.3+other'), 0)
        self.assertEqual(compare('1.2.3+a.b', '1.2.3+c.d'), 0)
        self.assertEqual(compare('v1.2.3', '1.2.3'), 0)
        self.assertEqual(compare('1.2.3', '1.2.3'), 0)

    def test_prerelease_ordering(self):
        # a version WITH a prerelease is LOWER than the same without
        self.assertEqual(compare('1.2.3', '1.2.3-asdf'), 1)
        self.assertEqual(compare('0.0.0', '0.0.0-foo'), 1)
        self.assertEqual(compare('1.2.3', '1.2.3-4'), 1)
        self.assertEqual(compare('1.2.3', '1.2.3-4-foo'), 1)
        self.assertEqual(compare('1.2.3-5-foo', '1.2.3-5'), 1)
        self.assertEqual(compare('1.2.3-5', '1.2.3-4'), 1)
        self.assertEqual(compare('1.2.3-5-foo', '1.2.3-5-Foo'), 1)
        self.assertEqual(compare('3.0.0', '2.7.2+asdf'), 1)
        self.assertEqual(compare('1.2.3-a.10', '1.2.3-a.5'), 1)
        self.assertEqual(compare('1.2.3-a.b', '1.2.3-a.5'), 1)
        self.assertEqual(compare('1.2.3-a.b', '1.2.3-a'), 1)
        self.assertEqual(
            compare('1.2.3-a.b.c.10.d.5', '1.2.3-a.b.c.5.d.100'), 1)
        self.assertEqual(compare('1.2.3-r2', '1.2.3-r100'), 1)
        self.assertEqual(compare('1.2.3-r100', '1.2.3-R2'), 1)

    def test_identifiers_semver_rule(self):
        # numeric identifiers < alphanumeric
        self.assertEqual(compare('1.2.3-1', '1.2.3-alpha'), -1)
        self.assertEqual(compare('1.2.3-alpha', '1.2.3-1'), 1)
        # numerals compared numerically
        self.assertEqual(compare('1.2.3-2', '1.2.3-10'), -1)
        self.assertEqual(compare('1.2.3-10', '1.2.3-2'), 1)
        # alphanumeric in ASCII lexical order
        self.assertEqual(compare('1.2.3-alpha', '1.2.3-beta'), -1)
        self.assertEqual(compare('1.2.3-alpha', '1.2.3-Alpha'), 1)
        # a larger set of pre-release fields has higher precedence
        self.assertEqual(compare('1.2.3-alpha', '1.2.3-alpha.1'), -1)
        self.assertEqual(compare('1.2.3-alpha.1', '1.2.3-alpha'), 1)
        # equal prereleases
        self.assertEqual(compare('1.2.3-alpha.1', '1.2.3-alpha.1'), 0)
        self.assertEqual(compare('1.2.3-0', '1.2.3-0'), 0)

    def test_sign_symmetry_and_type(self):
        self.assertIsInstance(compare('1.0.0', '2.0.0'), int)
        for a, b in (('1.2.3', '1.2.4'), ('1.2.3-alpha.1', '1.2.3-beta'),
                     ('1.2.3', '1.2.3'), ('2.0.0', '1.0.0')):
            self.assertEqual(compare(a, b), -compare(b, a))

    def test_invalid_version_raises_valueerror(self):
        for v in ('1.2', '1', '1.2.3.4', '', 'garbage', '=1.2.3', 'V1.2.3',
                  '01.2.3', '1.2.3-01', '1.2.3+', '1.2.3-alpha..1'):
            with self.assertRaises(ValueError):
                compare(v, '1.2.3')
            with self.assertRaises(ValueError):
                compare('1.2.3', v)


class NeverRaisesTests(unittest.TestCase):
    def test_satisfies_never_raises(self):
        bad_versions = ['1.2', '', 'garbage', None, '=1.2.3', '1.2.3+']
        bad_ranges = ['>=', '~', 'invalid', '>=1.2.3 invalid', 5, None,
                      '><1.2.3', '1.2.3 -']
        for v in bad_versions:
            for r in bad_ranges:
                result = S(v, r)
                self.assertIn(result, (True, False))


if __name__ == '__main__':
    unittest.main()
