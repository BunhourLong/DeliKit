"""Tests for ignore.ignored() covering the gitignore PATTERN FORMAT spec.

Each numbered test maps to a case in the task's case list, plus a few
extra checks (ranges, unclosed classes, leading-slash anchoring).
"""

import unittest

from ignore import ignored


class GitignoreSpecTests(unittest.TestCase):
    def check(self, expected, patterns, path, is_dir=False):
        self.assertEqual(
            ignored(patterns, path, is_dir=is_dir),
            expected,
            "patterns=%r path=%r is_dir=%r" % (patterns, path, is_dir),
        )

    # ---- case list ----

    def test_01_wildcard_extension(self):
        self.check(True, ["*.log"], "server.log")
        self.check(False, ["*.log"], "server.txt")

    def test_02_case_sensitive(self):
        self.check(False, ["*.log"], "Server.LOG")

    def test_03_comment_and_blank_lines(self):
        self.check(False, ["# build output", ""], "build")

    def test_04_leading_hash_is_comment(self):
        self.check(False, ["#*.log"], "a.log")

    def test_05_blank_and_whitespace_only_lines(self):
        self.check(False, ["", "   "], "x")

    def test_06_leading_spaces_are_significant(self):
        self.check(False, [" #x"], "#x")
        self.check(True, [" #x"], " #x")

    def test_07_unescaped_trailing_spaces_stripped(self):
        self.check(True, ["foo   "], "foo")
        self.check(False, ["foo   "], "foo   ")

    def test_08_escaped_trailing_space_kept(self):
        self.check(True, ["foo\\ "], "foo ")
        self.check(False, ["foo\\ "], "foo")

    def test_09_escaped_hash(self):
        self.check(True, ["\\#*.log"], "#a.log")
        self.check(False, ["\\#*.log"], "a.log")

    def test_10_escaped_bang(self):
        self.check(True, ["\\!important"], "!important")
        self.check(False, ["\\!important"], "important")

    def test_11_backslash_escapes_wildcard(self):
        self.check(True, ["\\*.log"], "*.log")
        self.check(False, ["\\*.log"], "a.log")

    def test_12_negation_last_match_wins(self):
        self.check(False, ["*.log", "!keep.log"], "keep.log")
        self.check(True, ["!keep.log", "*.log"], "keep.log")

    def test_13_parent_exclusion_blocks_reinclusion(self):
        self.check(True, ["build/", "!build/out.o"], "build/out.o")

    def test_14_star_matches_contents_not_the_dir(self):
        self.check(False, ["build/*", "!build/out.o"], "build/out.o")

    def test_15_trailing_doublestar_contents_only(self):
        self.check(False, ["build/**", "!build/out.o"], "build/out.o")

    def test_16_trailing_slash_matches_dirs_only(self):
        self.check(False, ["build/"], "build")
        self.check(True, ["build/"], "build", is_dir=True)
        self.check(True, ["build/"], "build/out.o")

    def test_17_bare_name_matches_files_and_dirs(self):
        self.check(True, ["build"], "build")
        self.check(True, ["build"], "build/out.o")

    def test_18_star_slash_needs_a_component(self):
        self.check(False, ["build/*"], "build", is_dir=True)
        self.check(True, ["build/*"], "build/x/y")

    def test_19_lone_trailing_slash_does_not_anchor(self):
        self.check(True, ["build/"], "src/build/out.o")
        self.check(False, ["/build/"], "src/build", is_dir=True)

    def test_20_middle_slash_anchors_to_root(self):
        self.check(True, ["src/*.py"], "src/a.py")
        self.check(False, ["src/*.py"], "src/sub/a.py")
        self.check(True, ["*.py"], "src/sub/a.py")

    def test_21_anchored_two_component_pattern(self):
        self.check(True, ["doc/frotz"], "doc/frotz")
        self.check(False, ["doc/frotz"], "a/doc/frotz")

    def test_22_bare_pattern_matches_whole_component(self):
        self.check(True, ["foo"], "a/b/foo")
        self.check(True, ["foo"], "a/foo/b")
        self.check(False, ["foo"], "foobar")

    def test_23_star_does_not_cross_slash(self):
        self.check(False, ["a/*.log"], "a/b/c.log")
        self.check(True, ["a/*.log"], "a/c.log")

    def test_24_question_mark(self):
        self.check(False, ["x/a?b"], "x/a/b")
        self.check(True, ["a?c"], "abc")
        self.check(False, ["a?c"], "ac")

    def test_25_character_classes(self):
        self.check(False, ["x/a[!z]b"], "x/a/b")
        self.check(True, ["src/[ab].py"], "src/b.py")
        self.check(False, ["src/[ab].py"], "src/c.py")

    def test_26_leading_doublestar(self):
        self.check(True, ["**/foo"], "foo")
        self.check(True, ["**/foo"], "a/b/foo")
        self.check(False, ["**/foo"], "a/fooo")

    def test_27_leading_doublestar_two_components(self):
        self.check(True, ["**/foo/bar"], "foo/bar")
        self.check(True, ["**/foo/bar"], "x/y/foo/bar")

    def test_28_middle_doublestar(self):
        self.check(True, ["a/**/b"], "a/b")
        self.check(True, ["a/**/b"], "a/x/b")
        self.check(True, ["a/**/b"], "a/x/y/b")
        self.check(False, ["a/**/b"], "ab")
        self.check(True, ["a/**/*.log"], "a/x.log")

    def test_29_trailing_doublestar(self):
        self.check(False, ["abc/**"], "abc", is_dir=True)
        self.check(True, ["abc/**"], "abc/x", is_dir=True)
        self.check(True, ["abc/**"], "abc/x/y")

    def test_30_other_doublestar_runs_are_regular_stars(self):
        self.check(True, ["a**b"], "axb")
        self.check(False, ["a**b"], "a/x/b")

    def test_31_wildcards_match_leading_dots(self):
        self.check(True, ["*"], ".env")

    def test_32_parent_excluded_by_star_blocks_reinclusion(self):
        self.check(True, ["*", "!keep.log"], "sub/keep.log")
        self.check(False, ["*", "!keep.log"], "keep.log")

    def test_33_negated_doublestar_blocked_by_excluded_parent(self):
        self.check(True, ["build/", "!build/**"], "build/out.o")

    def test_34_matching_ancestor_dir_prunes_contents(self):
        self.check(True, ["*.log"], "app.log/x.txt")
        self.check(True, ["a/b"], "a/b/c")
        self.check(True, ["build"], "build/x/y")

    def test_35_no_patterns_and_negation_alone_exclude_nothing(self):
        self.check(False, [], "x")
        self.check(False, ["!build"], "build")

    def test_36_negation_of_dir_itself_unblocks_contents(self):
        self.check(False, ["build/", "!build/"], "build/out.o")

    def test_37_negation_order_on_the_path_itself(self):
        self.check(False, ["a", "!a"], "a")
        self.check(True, ["!a", "a"], "a")

    # ---- extras ----

    def test_class_ranges(self):
        self.check(True, ["x/[a-c].txt"], "x/b.txt")
        self.check(False, ["x/[a-c].txt"], "x/d.txt")

    def test_unclosed_bracket_is_literal(self):
        self.check(True, ["x[a"], "x[a")
        self.check(False, ["x[a"], "xba")

    def test_leading_slash_anchors_to_root(self):
        self.check(True, ["/build"], "build")
        self.check(False, ["/build"], "src/build")

    def test_reinclusion_of_dir_matched_by_content_pattern(self):
        self.check(False, ["build/*", "!build/keep"], "build/keep/o.txt")

    # ---- repair round 2 (class handling, verified against git's wildmatch) ----

    def test_fix_a_reversed_range_keeps_its_low_endpoint(self):
        # each class token is tested literally before the `-` range, so the
        # low endpoint of a reversed range is still a member
        self.check(True, ["[z-a]"], "z")
        self.check(False, ["[z-a]"], "b")
        self.check(False, ["[z-a]"], "a")
        # a directory component matching the class prunes its contents
        self.check(True, ["[z-a]"], "z/x")
        self.check(True, ["[a-Z]"], "a")

    def test_fix_a_reversed_negated_range_rejects_low_endpoint(self):
        # the low endpoint is a member, so the negated class rejects it
        self.check(False, ["[^z-a]"], "z")
        self.check(True, ["[^z-a]"], "a")
        self.check(True, ["[^z-a]"], "c")
        self.check(False, ["a[^z-a]b"], "azb")
        self.check(True, ["a[^z-a]b"], "acb")
        self.check(False, ["a[^z-a]b"], "a/b")

    def test_fix_a_reversed_range_reinclusion(self):
        # `*` excludes z; `![z-a]` matches z (its low endpoint) and
        # re-includes it — the negation decides
        self.check(False, ["*", "![z-a]"], "z")
        self.check(True, ["*", "![z-a]"], "b")

    def test_fix_b_escaped_high_range_endpoint(self):
        # git unescapes the byte after `-`: [a-\d] is the range a-d
        self.check(True, ["[a-\\d]"], "c")
        self.check(True, ["[a-\\d]"], "d")
        self.check(False, ["[a-\\d]"], "e")

    def test_fix_c_positive_range_never_spans_slash(self):
        # `.`-`0` spans 0x2F; git's classes never match `/`
        self.check(False, ["a[.-0]b"], "a/b")
        self.check(True, ["a[.-0]b"], "a.b")
        self.check(True, ["a[.-0]b"], "a0b")
        # negated classes already exclude `/`
        self.check(False, ["a[^.-0]b"], "a/b")
        self.check(True, ["a[^.-0]b"], "a-b")
        self.check(False, ["[/]"], "x")  # literal `/` member dropped

    def test_fix_c_range_touching_slash_keeps_other_members(self):
        # only `/` itself is excluded; the rest of the range stays
        self.check(True, ["[.--/]"], ".")  # [0x2E, 0x2E] survives
        self.check(True, ["[.--/]"], "./x")  # dir `.` pruned
        self.check(True, ["[/-0]"], "0")  # [0x30, 0x30] survives
        self.check(False, ["[!--/]"], "-")  # 0x21-0x2E members
        self.check(False, ["[!--/]"], ".")
        self.check(True, ["[!--/]"], "0")  # outside the surviving range
        # negated: `/` and every surviving range member are excluded
        self.check(False, ["[^.-/]"], ".")
        self.check(True, ["[^.-/]"], "-")
        self.check(True, ["[^.-/]"], "0")
        # [^!--/] is the range !- (0x21-0x2D); `.` is outside it
        self.check(False, ["a[^!--/]b"], "a-b")
        self.check(False, ["a[^!--/]b"], "a!b")
        self.check(True, ["a[^!--/]b"], "a.b")

    def test_fix_f_dash_bracket_rule_tests_the_raw_byte(self):
        # the `-]` literal-hyphen rule fires on the raw byte after `-`,
        # before unescaping: [0-\]] is the range 0x30-0x5D
        self.check(True, ["[0-\\]]"], "A")
        self.check(True, ["[0-\\]]"], "1")
        self.check(True, ["[0-\\]]"], "]")
        self.check(False, ["[0-\\]]"], "-")
        self.check(False, ["[0-\\]]"], "a")
        # a-] is reversed (0x61 > 0x5D): only the low endpoint matches
        self.check(True, ["[a-\\]]"], "a")
        self.check(False, ["[a-\\]]"], "-")
        self.check(False, ["[a-\\]]"], "]")
        # in [0-]] the raw `]` after `-` closes the class; `-` is a member
        self.check(True, ["[0-]]"], "0]")
        self.check(True, ["[0-]]"], "-]")
        self.check(False, ["[0-]]"], "1]")

    def test_fix_d_trailing_tab_is_an_ordinary_byte(self):
        # git's trim_trailing_spaces tests only `' '`; tabs stay in the pattern
        self.check(False, ["a\t"], "a")
        self.check(True, ["a\t"], "a\t")
        self.check(False, ["a\t "], "a")  # trailing space stripped -> pattern `a\t`
        self.check(True, ["a\t "], "a\t")
        self.check(False, ["\t"], "x")  # tab-only line: literal-tab pattern

    def test_fix_e_trailing_lone_backslash_never_matches(self):
        # git consumes the escaped "next" char, which does not exist here
        self.check(False, ["a\\"], "a\\")
        self.check(False, ["a\\"], "a")
        self.check(True, ["a\\\\"], "a\\")  # escaped backslash is a literal

    # ---- verified-correct behaviors previously untested ----

    def test_negated_class_matches_outside_the_set(self):
        self.check(True, ["[^ab]"], "c")
        self.check(False, ["[^ab]"], "a")

    def test_question_mark_matches_leading_dot(self):
        self.check(True, ["?env"], ".env")

    def test_anchored_dir_pattern_does_not_match_a_file(self):
        self.check(False, ["/build/"], "build", is_dir=False)

    def test_leading_doublestar_dir_pattern_matches(self):
        self.check(True, ["**/build/"], "a/build", is_dir=True)

    def test_anchored_glob_with_negation(self):
        self.check(False, ["/*.log", "!/keep.log"], "sub/x.log")
        self.check(True, ["/*.log", "!/keep.log"], "x.log")

    def test_trailing_doublestar_needs_something_inside(self):
        self.check(False, ["a/**"], "a", is_dir=False)
        self.check(True, ["a/**"], "a/b")


if __name__ == "__main__":
    unittest.main()
