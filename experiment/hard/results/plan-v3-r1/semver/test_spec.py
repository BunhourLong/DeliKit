"""Spec tests for semver.py: node-semver default-option behaviour.

Each test below corresponds to a case in the task brief's case list.
"""

import unittest

from semver import compare, satisfies


def _raises_value_error(test, a, b):
    try:
        compare(a, b)
    except ValueError:
        return True
    except Exception:
        return False
    return False


class Case1_EmptyAndBrokenRanges(unittest.TestCase):
    def test_empty_range_is_any(self):
        self.assertTrue(satisfies("1.2.3", ""))

    def test_whitespace_version_is_invalid(self):
        # "  " trims to "" and fails the strict version regex (node's
        # Range.test parses the trimmed version first)
        self.assertFalse(satisfies("  ", "*"))

    def test_empty_version_invalid(self):
        self.assertFalse(satisfies("", "*"))

    def test_single_pipe_invalid(self):
        self.assertFalse(satisfies("1.2.3", "|"))


class Case2_VPrefixes(unittest.TestCase):
    def test_v_version_matches_exact(self):
        self.assertTrue(satisfies("v1.2.3", "1.2.3"))

    def test_compare_v_is_zero(self):
        self.assertEqual(compare("v1.2.3", "1.2.3"), 0)

    def test_caret_with_v(self):
        self.assertTrue(satisfies("1.2.4", "^v1.2.3"))

    def test_bare_v_xrange(self):
        self.assertTrue(satisfies("1.2.4", "v1"))

    def test_uppercase_v_invalid(self):
        self.assertTrue(_raises_value_error(self, "V1.2.3", "1.2.3"))

    def test_equals_prefix_invalid_version(self):
        self.assertTrue(_raises_value_error(self, "=1.2.3", "1.2.3"))


class Case3_LeadingZeros(unittest.TestCase):
    def test_leading_zero_major(self):
        self.assertFalse(satisfies("01.2.3", "*"))

    def test_leading_zero_minor(self):
        self.assertFalse(satisfies("1.02.3", "*"))

    def test_leading_zero_prerelease(self):
        self.assertFalse(satisfies("1.2.3-01", "*"))

    def test_leading_zero_prerelease_compare(self):
        self.assertTrue(
            _raises_value_error(self, "1.2.3-alpha.01", "1.2.3-alpha.1"))


class Case4_TooBig(unittest.TestCase):
    def test_above_max_safe_integer(self):
        self.assertFalse(satisfies("9007199254740992.0.0", "*"))

    def test_compare_above_max_safe_integer(self):
        self.assertTrue(
            _raises_value_error(self, "9007199254740992.0.0", "1.0.0"))

    def test_huge_range_string(self):
        self.assertFalse(satisfies("1.2.3", "x" * 300))

    def test_huge_version_string(self):
        self.assertTrue(_raises_value_error(self, "x" * 300, "1.0.0"))


class Case5_PrereleaseGateBasics(unittest.TestCase):
    def test_star_never_enables_prerelease(self):
        self.assertFalse(satisfies("1.0.0-alpha", "*"))

    def test_gte000_never_enables_prerelease(self):
        self.assertFalse(satisfies("1.0.0-alpha", ">=0.0.0"))

    def test_gte0000(self):
        self.assertTrue(satisfies("0.0.0-0", ">=0.0.0-0"))

    def test_gte000_excludes_prerelease_zero(self):
        self.assertFalse(satisfies("0.0.0-0", ">=0.0.0"))

    def test_gt_star_is_null_set(self):
        self.assertFalse(satisfies("0.0.0", ">*"))

    def test_gte_star_is_any(self):
        self.assertTrue(satisfies("1.2.3", ">=*"))

    def test_comparator_set(self):
        self.assertTrue(satisfies("1.9.9", ">=0.0.0 <2.0.0"))

    def test_comparator_set_upper_excluded(self):
        self.assertFalse(satisfies("2.0.0", ">=0.0.0 <2.0.0"))


class Case6_PrereleaseInclusionRule(unittest.TestCase):
    def test_matching_tuple(self):
        self.assertTrue(satisfies("1.2.3-beta", ">=1.2.3-alpha <2.0.0"))

    def test_wrong_tuple(self):
        self.assertFalse(satisfies("1.2.4-beta", ">=1.2.3-alpha <2.0.0"))

    def test_no_prerelease_comparator(self):
        self.assertFalse(satisfies("1.2.3-beta", "<1.2.3"))

    def test_caret_no_prerelease_comparator(self):
        self.assertFalse(satisfies("1.5.0-beta", "^1.2.3"))

    def test_caret_with_prerelease_lower(self):
        self.assertTrue(satisfies("1.2.3-beta", "^1.2.3-alpha"))

    def test_caret_zero_prerelease(self):
        self.assertFalse(satisfies("1.2.3-beta", "^1.2.0"))

    def test_tilde_same_prerelease(self):
        self.assertTrue(satisfies("1.2.3-beta", "~1.2.3-beta"))

    def test_tilde_wrong_tuple(self):
        self.assertFalse(satisfies("1.2.4-beta", "~1.2.3-beta"))

    def test_alternative_gate_per_set(self):
        self.assertFalse(satisfies("1.3.0-beta", ">=1.2.3-alpha || >=0.0.1"))

    def test_alternative_gate_per_set_match(self):
        self.assertTrue(satisfies("1.2.3-beta", ">=1.2.3-alpha || >=0.0.1"))


class Case7_Caret(unittest.TestCase):
    def test_0_2(self):
        self.assertTrue(satisfies("0.2.9", "^0.2.3"))
        self.assertFalse(satisfies("0.3.0", "^0.2.3"))

    def test_0_0(self):
        self.assertTrue(satisfies("0.0.3", "^0.0.3"))
        self.assertFalse(satisfies("0.0.4", "^0.0.3"))

    def test_0_0_x(self):
        self.assertTrue(satisfies("0.0.9", "^0.0.x"))
        self.assertFalse(satisfies("0.1.0", "^0.0.x"))

    def test_0(self):
        self.assertTrue(satisfies("0.9.9", "^0"))
        self.assertFalse(satisfies("1.0.0", "^0"))

    def test_1_2(self):
        self.assertTrue(satisfies("1.9.9", "^1.2"))
        self.assertFalse(satisfies("2.0.0", "^1.2"))

    def test_1_x(self):
        self.assertTrue(satisfies("1.5.0", "^1.x"))

    def test_caret_star(self):
        self.assertTrue(satisfies("1.2.3", "^*"))

    def test_bare_caret_invalid(self):
        self.assertFalse(satisfies("1.2.3", "^"))

    def test_space_after_caret(self):
        self.assertTrue(satisfies("1.2.4", "^ 1.2.3"))


class Case8_MinusZeroUpperBound(unittest.TestCase):
    def test_tilde_upper_is_1_3_0_0(self):
        self.assertFalse(satisfies("1.3.0-0", "~1.2.3"))


class Case9_Tilde(unittest.TestCase):
    def test_1_2_3(self):
        self.assertTrue(satisfies("1.2.9", "~1.2.3"))
        self.assertFalse(satisfies("1.3.0", "~1.2.3"))

    def test_1_2(self):
        self.assertTrue(satisfies("1.2.9", "~1.2"))
        self.assertFalse(satisfies("1.3.0", "~1.2"))

    def test_1(self):
        self.assertTrue(satisfies("1.9.9", "~1"))
        self.assertFalse(satisfies("2.0.0", "~1"))

    def test_0(self):
        self.assertTrue(satisfies("0.9.9", "~0"))
        self.assertFalse(satisfies("1.0.0", "~0"))

    def test_0_0_1(self):
        self.assertTrue(satisfies("0.0.1", "~0.0.1"))
        # tilde allows patch-level changes even when minor is 0
        self.assertTrue(satisfies("0.0.2", "~0.0.1"))
        self.assertFalse(satisfies("0.1.0", "~0.0.1"))

    def test_prerelease_lower_bound(self):
        self.assertTrue(satisfies("1.2.3-beta.3", "~1.2.3-beta.2"))
        self.assertFalse(satisfies("1.2.4-beta", "~1.2.3-beta.2"))

    def test_tilde_gt_alias(self):
        self.assertTrue(satisfies("1.2.5", "~>1.2.3"))

    def test_space_after_tilde(self):
        self.assertTrue(satisfies("1.2.4", "~ 1.2.3"))


class Case10_XRanges(unittest.TestCase):
    def test_1(self):
        self.assertTrue(satisfies("1.9.9", "1"))
        self.assertFalse(satisfies("2.0.0", "1"))

    def test_1_x(self):
        self.assertTrue(satisfies("1.9.9", "1.x"))

    def test_1_x_x(self):
        self.assertTrue(satisfies("1.9.9", "1.x.x"))

    def test_1_2(self):
        self.assertTrue(satisfies("1.2.9", "1.2"))
        self.assertFalse(satisfies("1.3.0", "1.2"))

    def test_1_2_x(self):
        self.assertTrue(satisfies("1.2.9", "1.2.x"))

    def test_eq_1_2(self):
        self.assertTrue(satisfies("1.2.9", "=1.2"))
        self.assertFalse(satisfies("1.3.0", "=1.2"))

    def test_v1(self):
        self.assertTrue(satisfies("1.2.4", "v1"))

    def test_1_x_3_patch_ignored(self):
        self.assertTrue(satisfies("1.9.9", "1.x.3"))

    def test_xrange_prerelease_discarded(self):
        self.assertTrue(satisfies("1.2.9", "1.2.x-beta"))

    def test_xrange_prerelease_never_enables(self):
        self.assertFalse(satisfies("1.2.3-beta", "1.2.x-beta"))

    def test_x(self):
        self.assertTrue(satisfies("5.0.0", "x"))

    def test_capital_x(self):
        self.assertTrue(satisfies("5.0.0", "X"))


class Case11_PlainComparators(unittest.TestCase):
    def test_gt_1_2(self):
        self.assertFalse(satisfies("1.2.9", ">1.2"))
        self.assertTrue(satisfies("1.3.0", ">1.2"))

    def test_gt_1(self):
        self.assertFalse(satisfies("1.99.99", ">1"))
        self.assertTrue(satisfies("2.0.0", ">1"))

    def test_lte_1_2(self):
        self.assertTrue(satisfies("1.2.99", "<=1.2"))
        self.assertFalse(satisfies("1.3.0", "<=1.2"))

    def test_lte_1(self):
        self.assertTrue(satisfies("1.99.99", "<=1"))
        self.assertFalse(satisfies("2.0.0", "<=1"))

    def test_lt_1(self):
        self.assertTrue(satisfies("0.9.9", "<1"))
        self.assertFalse(satisfies("1.0.0", "<1"))
        self.assertFalse(satisfies("1.0.0-0", "<1"))

    def test_gte_1(self):
        self.assertTrue(satisfies("1.0.0", ">=1"))
        self.assertFalse(satisfies("1.0.0-0", ">=1"))

    def test_gte_1_2(self):
        self.assertTrue(satisfies("1.2.0", ">=1.2"))

    def test_eq_with_space(self):
        self.assertTrue(satisfies("1.2.3", "= 1.2.3"))


class Case12_WhitespaceAndInvalidOps(unittest.TestCase):
    def test_space_after_gte(self):
        self.assertTrue(satisfies("1.2.3", ">= 1.2.3"))

    def test_space_in_set(self):
        self.assertTrue(satisfies("1.2.3", ">=1.2.3 < 2.0.0"))

    def test_operator_then_operator(self):
        self.assertFalse(satisfies("1.2.3", "> = 1.2.3"))

    def test_operator_without_version(self):
        self.assertFalse(satisfies("1.2.3", ">="))

    def test_bad_alternative_kills_range(self):
        self.assertFalse(satisfies("1.2.3", "1.2.3 || >="))

    def test_tilde_eq_valid(self):
        # "~=1.2.3" is a tilde on 1.2.3: node's TILDE regex uses XRANGEPLAIN,
        # whose "[v=\s]*" prefix tolerates "=" (Fix E)
        self.assertTrue(satisfies("1.2.3", "~=1.2.3"))

    def test_bang_eq_invalid(self):
        self.assertFalse(satisfies("1.2.3", "!=1.2.3"))


class Case13_HyphenRanges(unittest.TestCase):
    def test_exact_ends(self):
        self.assertTrue(satisfies("2.0.0", "1.2.3 - 2.0.0"))
        self.assertFalse(satisfies("2.0.1", "1.2.3 - 2.0.0"))
        self.assertFalse(satisfies("1.2.2", "1.2.3 - 2.0.0"))

    def test_partial_lower(self):
        self.assertTrue(satisfies("1.2.0", "1.2 - 2.3.4"))
        self.assertFalse(satisfies("1.1.9", "1.2 - 2.3.4"))

    def test_partial_upper_excludes_prereleases(self):
        self.assertTrue(satisfies("2.3.99", "1.2.3 - 2.3"))
        self.assertFalse(satisfies("2.4.0", "1.2.3 - 2.3"))

    def test_partial_major_upper(self):
        self.assertTrue(satisfies("2.9.9", "1.2.3 - 2"))
        self.assertFalse(satisfies("3.0.0", "1.2.3 - 2"))

    def test_no_space_before_is_prerelease_not_hyphen(self):
        self.assertFalse(satisfies("1.2.3", "1.2.3-2.0.0"))
        self.assertEqual(compare("1.2.3", "1.2.3-2.0.0"), 1)

    def test_no_left_space_invalid(self):
        self.assertFalse(satisfies("1.2.3", "1.2.3 -2.0.0"))

    def test_mid_set_invalid(self):
        self.assertFalse(satisfies("1.2.3", ">=1.1.0 1.2.3 - 2.0.0"))

    def test_star_lower(self):
        self.assertTrue(satisfies("1.0.0", "* - 1.2.3"))
        self.assertFalse(satisfies("1.2.4", "* - 1.2.3"))

    def test_star_upper(self):
        self.assertTrue(satisfies("9.9.9", "1.2.3 - *"))

    def test_prerelease_upper_is_lte(self):
        self.assertTrue(
            satisfies("2.3.4-beta.1", "1.2.3 - 2.3.4-beta.1"))
        self.assertFalse(
            satisfies("2.3.4-beta.2", "1.2.3 - 2.3.4-beta.1"))
        self.assertFalse(satisfies("2.3.4", "1.2.3 - 2.3.4-beta.1"))

    def test_prerelease_lower(self):
        self.assertTrue(satisfies("1.2.3-beta", "1.2.3-alpha - 2.0.0"))


class Case14_Alternatives(unittest.TestCase):
    def test_trailing_empty_alternative_is_any(self):
        self.assertTrue(satisfies("9.9.9", "1.2.3 ||"))

    def test_leading_empty_alternative_is_any(self):
        self.assertTrue(satisfies("9.9.9", "|| 1.2.3"))

    def test_only_pipes_is_any(self):
        self.assertTrue(satisfies("9.9.9", "||"))

    def test_single_pipe_invalid(self):
        self.assertFalse(satisfies("1.2.3", "|"))

    def test_garbage_alternative_kills_range(self):
        self.assertFalse(satisfies("1.2.3", "1.2.3 || garbage"))

    def test_union(self):
        self.assertTrue(satisfies("1.2.3", "1.2.3 || 2.3.4"))
        self.assertTrue(satisfies("2.3.4", "1.2.3 || 2.3.4"))
        self.assertFalse(satisfies("3.0.0", "1.2.3 || 2.3.4"))


class Case15_UnsatisfiableButValid(unittest.TestCase):
    def test_two_exacts(self):
        self.assertFalse(satisfies("1.2.3", "1.2.3 2.0.0"))

    def test_crossed_comparators(self):
        self.assertFalse(satisfies("1.2.3", ">2 <1"))


class Case16_BuildMetadata(unittest.TestCase):
    def test_compare_ignores_build(self):
        self.assertEqual(compare("1.0.0+a", "1.0.0+b"), 0)
        self.assertEqual(compare("1.2.3+e", "1.2.3"), 0)

    def test_satisfies_ignores_version_build(self):
        self.assertTrue(satisfies("1.2.3+z", "1.2.3"))

    def test_satisfies_ignores_range_build(self):
        self.assertTrue(satisfies("1.2.3", "1.2.3+build"))


class Case17_Precedence(unittest.TestCase):
    def test_release_gt_prerelease(self):
        self.assertEqual(compare("1.2.3", "1.2.3-0"), 1)
        self.assertEqual(compare("1.0.0-alpha", "1.0.0"), -1)

    def test_identifier_growth(self):
        self.assertEqual(compare("1.2.3-alpha", "1.2.3-alpha.1"), -1)
        self.assertEqual(
            compare("1.2.3-alpha.1", "1.2.3-alpha.beta"), -1)
        self.assertEqual(compare("1.2.3-beta.2", "1.2.3-beta.11"), -1)
        self.assertEqual(compare("1.2.3-beta.11", "1.2.3-rc.1"), -1)

    def test_numeric_before_alphanumeric(self):
        self.assertEqual(compare("1.2.3-1", "1.2.3-alpha"), -1)

    def test_numeric_ids_compare_numerically(self):
        self.assertEqual(compare("1.2.3-2", "1.2.3-10"), -1)

    def test_longer_list_wins(self):
        self.assertEqual(compare("1.2.3-0", "1.2.3-0.0"), -1)

    def test_ascii_case(self):
        self.assertEqual(compare("1.2.3-Alpha", "1.2.3-alpha"), -1)

    def test_numeric_major(self):
        self.assertEqual(compare("1.10.0", "1.9.0"), 1)

    def test_trimmed(self):
        self.assertEqual(compare(" 1.2.3 ", "1.2.3"), 0)

    def test_invalid_versions_raise(self):
        self.assertTrue(_raises_value_error(self, "1.2.3", "1.2.3.0"))
        self.assertTrue(_raises_value_error(self, "abc", "1.0.0"))


class Case18_SameStringDifferentFunction(unittest.TestCase):
    def test_partial_as_version_is_invalid(self):
        self.assertFalse(satisfies("1.2", "1"))

    def test_partial_as_range_is_valid(self):
        self.assertTrue(satisfies("1.2.9", "1.2"))


class Case19_UnicodeDigits(unittest.TestCase):
    def test_arabic_indic_digits_invalid(self):
        self.assertTrue(_raises_value_error(self, "١.٢.٣", "1.2.3"))
        self.assertFalse(satisfies("١.٢.٣", "*"))


class ExtraBehaviors(unittest.TestCase):
    """Additional node-semver-consistent behaviour beyond the case list."""

    def test_hyphen_range_with_alternative(self):
        self.assertTrue(satisfies("1.4.0", "1.2.3 - 2.0.0 || 3.0.0"))
        self.assertTrue(satisfies("3.0.0", "1.2.3 - 2.0.0 || 3.0.0"))
        self.assertFalse(satisfies("3.0.1", "1.2.3 - 2.0.0 || 3.0.0"))

    def test_multi_character_x_is_invalid(self):
        self.assertFalse(satisfies("1.2.3", "xx"))

    def test_leading_zero_prerelease_in_range_invalid(self):
        self.assertFalse(satisfies("1.2.3-0", "1.2.3-01"))

    def test_release_never_equals_prerelease_range(self):
        self.assertFalse(satisfies("1.2.3", "1.2.3-beta.2"))

    def test_whitespace_version_matches_nothing(self):
        # after trimming, a whitespace-only version is invalid: it matches no
        # range at all (the range side is unaffected: "" is still ANY)
        self.assertFalse(satisfies("  ", "*"))
        self.assertFalse(satisfies("  ", "1.2.3"))
        self.assertFalse(satisfies("  ", ">=0.0.0-0"))
        self.assertTrue(satisfies("1.2.3", ""))

    def test_empty_range_never_enables_prerelease(self):
        self.assertFalse(satisfies("1.2.3-beta", ""))

    def test_caret_space_before_version(self):
        self.assertTrue(satisfies("1.2.4", "^v1.2.3"))
        self.assertTrue(satisfies("1.2.4", "~> 1.2.3"))

    def test_operators_require_a_version(self):
        self.assertFalse(satisfies("1.2.3", ">"))
        self.assertFalse(satisfies("1.2.3", "1.2.3 <"))

    def test_invalid_versions_never_raise_in_satisfies(self):
        for version in ("abc", "1.2", "1.2.3.0", "V1.2.3", "=1.2.3",
                        "1.2.3-", "1.2.3+", "+1.2.3", "1_.2.3"):
            self.assertFalse(satisfies(version, "*"))


class Case20_HyphenWithoutLowerBound(unittest.TestCase):
    """Fix A: node-semver has no lower-bound-less hyphen syntax; the bare
    "-" token is an invalid comparator, so the range is invalid (False,
    never a crash)."""

    def test_bare_dash_upper_only(self):
        self.assertFalse(satisfies("1.0.0", "- 2.0.0"))

    def test_bare_dash_in_alternative(self):
        self.assertFalse(satisfies("1.2.3", "1.2.3 || - 2.0.0"))

    def test_bare_dash_partial(self):
        self.assertFalse(satisfies("1.0.0", "- 1"))

    def test_bare_dash_v_prefix(self):
        self.assertFalse(satisfies("1.0.0", "- v1.2.3"))

    def test_bare_dash_returns_false_without_raising(self):
        for rng in ("- 2.0.0", "- 1", "- v1.2.3", "1.2.3 || - 2.0.0",
                    ">=0.0.0 - 2.0.0"):
            try:
                result = satisfies("1.2.3", rng)
            except Exception as exc:  # pragma: no cover - must not happen
                self.fail("satisfies raised %r for range %r" % (exc, rng))
            self.assertIs(result, False)


class Case21_LtPartialMinusZeroBound(unittest.TestCase):
    """Fix B: "<X.Y" and "<X.Y.x" desugar with the "-0" prerelease bound,
    as node's replaceXRange sets pr = '-0' for every "<" + partial case."""

    def test_lt_1_2(self):
        self.assertFalse(satisfies("1.2.0-0", ">=1.2.0-0 <1.2"))
        self.assertFalse(satisfies("1.2.0-0", "<1.2"))
        self.assertTrue(satisfies("1.1.9", "<1.2"))

    def test_lt_1_2_x(self):
        self.assertFalse(satisfies("1.2.0-0", ">=1.2.0-0 <1.2.x"))
        self.assertTrue(satisfies("1.1.9", "<1.2.x"))

    def test_lt_0_0(self):
        # <0.0 -> <0.0.0-0: a null set, since 0.0.0-0 is the smallest
        # version and "less than" excludes it
        self.assertFalse(satisfies("0.0.0-0", ">=0.0.0-0 <0.0"))
        self.assertFalse(satisfies("0.0.0", ">=0.0.0-0 <0.0"))
        self.assertFalse(satisfies("0.0.1", ">=0.0.0-0 <0.0"))


class Case22_NoWhitespaceBetweenComparators(unittest.TestCase):
    """Fix C: comparator sets are whitespace-separated."""

    def test_glued_comparators_invalid(self):
        self.assertFalse(satisfies("1.5.0", ">=1.2.3<2.0.0"))

    def test_spaced_comparators_valid(self):
        self.assertTrue(satisfies("1.5.0", ">=1.2.3 <2.0.0"))

    def test_glued_prerelease_comparator_invalid(self):
        self.assertFalse(satisfies("1.2.3", ">=1.2.3-alpha<2.0.0"))

    def test_glued_returns_false_without_raising(self):
        try:
            result = satisfies("1.2.3", ">=1.2.3<2.0.0")
        except Exception as exc:  # pragma: no cover - must not happen
            self.fail("satisfies raised %r" % (exc,))
        self.assertIs(result, False)


class Case23_BuildMetadataStripping(unittest.TestCase):
    """Fix D: build metadata is handled per version token; stripping must
    not manufacture validity."""

    def test_build_only_alternative_invalid(self):
        self.assertFalse(satisfies("1.2.3", "+build"))

    def test_invalid_build_alternative_kills_range(self):
        self.assertFalse(satisfies("1.2.3", "1.2.3 || +build"))

    def test_double_build_invalid(self):
        self.assertFalse(satisfies("1.2.3", "1.2.3+a+b"))

    def test_single_build_valid(self):
        self.assertTrue(satisfies("1.2.3", "1.2.3+build"))
        self.assertTrue(satisfies("1.2.3", "1.2.3+build.2"))
        self.assertTrue(satisfies("1.2.3", "1.2.3+build - 2.0.0"))

    def test_build_cases_return_false_without_raising(self):
        for rng in ("+build", "1.2.3 || +build", "1.2.3+a+b"):
            try:
                result = satisfies("1.2.3", rng)
            except Exception as exc:  # pragma: no cover - must not happen
                self.fail("satisfies raised %r for range %r" % (exc, rng))
            self.assertIs(result, False)


class Case24_VEqualsSpacePrefixInXRanges(unittest.TestCase):
    """Fix E: caret/tilde/x-range/hyphen positions tolerate node's
    "[v=\s]*" prefix (an optional mix of v, = and whitespace); plain
    comparator strictness is unchanged."""

    def test_caret_space_equals(self):
        self.assertTrue(satisfies("1.5.0", "^ =1.2.3"))

    def test_tilde_space_equals(self):
        self.assertTrue(satisfies("1.2.4", "~ =1.2.3"))

    def test_tilde_gt_alias(self):
        self.assertTrue(satisfies("1.2.5", "~>1.2.3"))

    def test_tilde_space_gt_merges(self):
        # node's TILDETRIM turns "~ >..." into "~>..."
        self.assertTrue(satisfies("1.2.5", "~ >1.2.3"))
        # ...but the ">" must then be followed by the version directly
        self.assertFalse(satisfies("1.2.5", "~ > 1.2.3"))

    def test_tilde_gt_space_gt_merges(self):
        self.assertTrue(satisfies("1.2.5", "~> >1.2.3"))
        self.assertFalse(satisfies("1.2.5", "~> > 1.2.3"))

    def test_tilde_eq(self):
        self.assertTrue(satisfies("1.2.3", "~=1.2.3"))

    def test_hyphen_bounds_tolerate_prefix(self):
        self.assertTrue(satisfies("2.0.0", "=1.2.3 - 2.0.0"))
        self.assertTrue(satisfies("2.0.0", "1.2.3 - =2.0.0"))
        self.assertFalse(satisfies("2.0.1", "=1.2.3 - 2.0.0"))

    def test_gt_space_equals_merges(self):
        # node's COMPARATORTRIM collapses "> =1.2.3" into ">=1.2.3"
        self.assertTrue(satisfies("1.2.3", "> =1.2.3"))
        # "< =2.0.0" collapses into "<=2.0.0"
        self.assertTrue(satisfies("1.5.0", "< =2.0.0"))
        self.assertFalse(satisfies("2.5.0", "< =2.0.0"))

    def test_plain_comparator_strictness_unchanged(self):
        # operator, space, equals, space: three separate tokens for node
        self.assertFalse(satisfies("1.2.3", "> = 1.2.3"))
        self.assertFalse(satisfies("1.2.3", "!=1.2.3"))
        # the "=" must be followed by the version directly to merge
        self.assertFalse(satisfies("1.2.3", "~ = 1.2.3"))
        self.assertFalse(satisfies("1.2.3", "^ = 1.2.3"))
        self.assertFalse(satisfies("1.2.3", ">= = 1.2.3"))
        # a plain comparator whose version token begins with "=" or more
        # than one "v" is invalid (node's COMPARATOR folds at most one "="
        # into the operator and allows a single "v" before the digits)
        for rng in ("==1.2.3", "===1.2.3", "= =1.2.3", ">= =1.2.3",
                    "<= =1.2.3", "vv1.2.3", "v=1.2.3", ">=v=1.2.3"):
            self.assertFalse(satisfies("1.2.3", rng))
        # an invalid comparator invalidates the whole range
        self.assertFalse(satisfies("2.0.0", "1.2.3 || ==2.0.0"))
        self.assertFalse(satisfies("2.0.0", ">=1.0.0 ==2.0.0"))
        # still valid: caret/tilde/x-range tokens keep the tolerant prefix
        self.assertTrue(satisfies("1.2.3", "^==1.2.3"))
        self.assertTrue(satisfies("1.2.3", "~==1.2.3"))
        self.assertTrue(satisfies("1.2.3", "~>==1.2.3"))
        # x-range versions keep the tolerant prefix
        self.assertTrue(satisfies("1.2.9", "==1.2.x"))
        # a partial version on a plain comparator desugars via x-range
        self.assertTrue(satisfies("1.2.0", ">= =1.2"))
        # COMPARATORTRIM still merges "> =1.2.3" into ">=1.2.3"
        self.assertTrue(satisfies("1.2.3", "> =1.2.3"))
        self.assertTrue(satisfies("1.2.3", ">= 1.2.3"))
        self.assertTrue(satisfies("1.2.3", ">=v1.2.3"))
        self.assertTrue(satisfies("1.2.3", "=1.2.3"))
        self.assertTrue(satisfies("v1.2.3", "1.2.3"))


class Case25_NoRangeLengthCap(unittest.TestCase):
    """Fix F: node's MAX_LENGTH guards version strings only."""

    def test_long_star_range_is_any(self):
        self.assertIs(satisfies("1.2.3", "* " * 130), True)

    def test_long_garbage_range_still_invalid(self):
        self.assertFalse(satisfies("1.2.3", "x" * 300))
        self.assertFalse(satisfies("1.2.3", "garbage " * 100))

    def test_long_version_string_still_invalid(self):
        self.assertFalse(satisfies("x" * 300, "*"))


class Case26_Contracts(unittest.TestCase):
    """Fix G: return types and the no-exception contract."""

    def test_satisfies_returns_bool(self):
        self.assertIs(satisfies("1.2.3", ">=1.0.0 <2.0.0"), True)
        self.assertIs(satisfies("2.0.0", ">=1.0.0 <2.0.0"), False)

    def test_compare_returns_int(self):
        self.assertIs(compare("1.2.3", "1.2.4"), -1)
        self.assertIs(compare("1.2.3", "1.2.3"), 0)
        self.assertIs(compare("1.2.4", "1.2.3"), 1)

    def test_newly_invalid_ranges_return_false_without_raising(self):
        for rng in ("- 2.0.0", ">=1.2.3<2.0.0", "+build", "1.2.3+a+b",
                    "==1.2.3", "> = 1.2.3"):
            try:
                result = satisfies("1.2.3", rng)
            except Exception as exc:  # pragma: no cover - must not happen
                self.fail("satisfies raised %r for range %r" % (exc, rng))
            self.assertIs(result, False)

    def test_compare_raises_for_every_invalid_version(self):
        for ver in ("1.2", "1.2.3.4", "=1.2.3", "1.2.3-01", "V1.2.3",
                    "1.2.3+", "1.2.3-", ""):
            self.assertTrue(
                _raises_value_error(self, ver, "1.2.3"), ver)


if __name__ == "__main__":
    unittest.main()
