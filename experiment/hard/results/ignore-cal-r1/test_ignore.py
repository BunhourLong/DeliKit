"""Tests for ignore.ignored, following the gitignore PATTERN FORMAT docs."""

import unittest

from ignore import ignored


class ExtensionAndBasenameTests(unittest.TestCase):
    def test_basename_match_at_any_depth(self):
        self.assertTrue(ignored(["*.log"], "src/app/main.log"))
        self.assertFalse(ignored(["*.log"], "src/app/main.txt"))

    def test_non_anchored_name_matches_directories_too(self):
        self.assertTrue(ignored(["bin"], "bin", is_dir=True))
        self.assertTrue(ignored(["bin"], "src/bin/file.txt"))

    def test_asterisk_does_not_cross_slashes(self):
        self.assertFalse(ignored(["src/*.py"], "src/app/main.py"))
        self.assertTrue(ignored(["src/*.py"], "src/main.py"))

    def test_asterisk_still_ignores_subtree_via_parent_dir(self):
        self.assertTrue(ignored(["*"], "a/b/c.txt"))
        self.assertTrue(ignored(["app"], "app/main.py"))

    def test_case_sensitive(self):
        self.assertFalse(ignored(["*.LOG"], "server.log"))
        self.assertFalse(ignored(["Build"], "build", is_dir=True))


class CommentAndBlankTests(unittest.TestCase):
    def test_comments_and_blanks_match_nothing(self):
        self.assertFalse(ignored(["# comment", "", "   "], "build"))

    def test_escaped_hash_is_a_pattern(self):
        self.assertTrue(ignored([r"\#file"], "#file"))
        self.assertFalse(ignored([r"\#file"], "xfile"))

    def test_hash_inside_pattern_is_literal(self):
        self.assertTrue(ignored(["a#b"], "a#b"))

    def test_trailing_spaces_are_trimmed(self):
        self.assertTrue(ignored(["build   "], "build"))
        self.assertTrue(ignored(["build   "], "build", is_dir=True))

    def test_escaped_trailing_space_is_kept(self):
        self.assertTrue(ignored([r"build\ "], "build "))
        self.assertFalse(ignored([r"build\ "], "build"))


class AnchoringTests(unittest.TestCase):
    def test_leading_slash_anchors(self):
        self.assertTrue(ignored(["/logs"], "logs", is_dir=True))
        self.assertFalse(ignored(["/logs"], "src/logs", is_dir=True))
        self.assertFalse(ignored(["/logs"], "src/logs/x.txt"))

    def test_middle_slash_anchors(self):
        self.assertTrue(ignored(["src/app/main.py"], "src/app/main.py"))
        self.assertFalse(ignored(["src/app/main.py"], "app/src/main.py"))
        self.assertFalse(ignored(["src/app/main.py"], "src/main.py"))

    def test_anchored_pattern_ignores_subtree(self):
        self.assertTrue(ignored(["src/app"], "src/app/main.py"))
        self.assertTrue(ignored(["src"], "src/app/main.py"))
        self.assertFalse(ignored(["src/app"], "src/lib/main.py"))

    def test_anchored_pattern_with_middle_slash(self):
        self.assertFalse(ignored(["docs/readme.md"], "a/b/docs/readme.md"))
        self.assertFalse(ignored(["docs/readme.md"], "docs/readme.txt"))


class DirOnlyTests(unittest.TestCase):
    def test_trailing_slash_matches_directories_only(self):
        self.assertTrue(ignored(["build/"], "build", is_dir=True))
        self.assertFalse(ignored(["build/"], "build", is_dir=False))
        self.assertFalse(ignored(["build/"], "src/build", is_dir=False))

    def test_dir_only_matches_at_any_depth(self):
        self.assertTrue(ignored(["build/"], "src/build", is_dir=True))
        self.assertTrue(ignored(["build/"], "src/build/out.txt"))
        self.assertFalse(ignored(["build/"], "src/building"))

    def test_dir_only_anchored(self):
        self.assertTrue(ignored(["/build/"], "build/out.txt"))
        self.assertFalse(ignored(["/build/"], "src/build/out.txt"))


class NegationTests(unittest.TestCase):
    def test_negation_overrides_earlier_pattern(self):
        self.assertFalse(ignored(["*.log", "!keep.log"], "keep.log"))
        self.assertTrue(ignored(["*.log", "!keep.log"], "other.log"))

    def test_negation_alone_means_not_ignored(self):
        self.assertFalse(ignored(["!keep.log"], "keep.log"))

    def test_negated_rule_can_be_negated_back(self):
        patterns = ["*.log", "!*.log", "keep.log"]
        self.assertTrue(ignored(patterns, "keep.log"))
        self.assertFalse(ignored(patterns, "other.log"))

    def test_negation_reincludes_directory_then_contents_follow_rules(self):
        patterns = ["build/", "!build/", "*.txt"]
        self.assertTrue(ignored(patterns, "build/notes.txt"))
        self.assertFalse(ignored(patterns, "build/notes.bin"))

    def test_negation_of_dir_reincls_descendants_by_default(self):
        patterns = ["build/", "!build/", "specific"]
        self.assertFalse(ignored(patterns, "build"))
        self.assertFalse(ignored(patterns, "build/out.txt"))

    def test_cannot_reinclude_under_excluded_directory(self):
        patterns = ["build/", "!build/keep.txt"]
        self.assertTrue(ignored(patterns, "build/keep.txt"))

    def test_escaped_bang_is_literal(self):
        self.assertTrue(ignored([r"\!important"], "!important"))
        self.assertFalse(ignored([r"\!important"], "important"))


class WildcardTests(unittest.TestCase):
    def test_question_mark(self):
        self.assertTrue(ignored(["doc?.txt"], "doc1.txt"))
        self.assertFalse(ignored(["doc?.txt"], "doc12.txt"))

    def test_question_mark_does_not_match_slash(self):
        self.assertFalse(ignored(["a?c"], "a/c"))

    def test_char_class(self):
        self.assertTrue(ignored(["[ab].txt"], "a.txt"))
        self.assertFalse(ignored(["[ab].txt"], "c.txt"))

    def test_char_class_range(self):
        self.assertTrue(ignored(["[a-c].txt"], "b.txt"))
        self.assertFalse(ignored(["[a-c].txt"], "d.txt"))

    def test_char_class_negated(self):
        self.assertTrue(ignored(["[!a].txt"], "b.txt"))
        self.assertFalse(ignored(["[!a].txt"], "a.txt"))

    def test_char_class_posix(self):
        self.assertTrue(ignored(["[[:digit:]].txt"], "1.txt"))
        self.assertFalse(ignored(["[[:digit:]].txt"], "a.txt"))

    def test_bracket_does_not_cross_slash(self):
        self.assertFalse(ignored(["[ab]"], "x/y"))
        # Directory ``a`` is ignored by ``[ab]``, so its contents are too.
        self.assertTrue(ignored(["[ab]"], "a/b"))

    def test_regex_metacharacters_are_literal(self):
        self.assertTrue(ignored(["a.txt"], "a.txt"))
        self.assertFalse(ignored(["a.txt"], "axtxt"))
        self.assertTrue(ignored(["a+b"], "a+b"))
        self.assertFalse(ignored(["a+b"], "aab"))
        self.assertTrue(ignored(["a(b)"], "a(b)"))
        self.assertFalse(ignored(["a(b)"], "ab"))


class DoubleAsteriskTests(unittest.TestCase):
    def test_leading_double_asterisk_matches_any_depth(self):
        self.assertTrue(ignored(["**/foo"], "foo"))
        self.assertTrue(ignored(["**/foo"], "a/b/foo"))
        self.assertFalse(ignored(["**/foo"], "a/foob"))

    def test_leading_double_asterisk_with_more_pattern(self):
        self.assertTrue(ignored(["**/foo/bar"], "foo/bar"))
        self.assertTrue(ignored(["**/foo/bar"], "a/foo/bar"))
        self.assertFalse(ignored(["**/foo/bar"], "a/bar"))

    def test_trailing_double_asterisk_matches_everything_inside(self):
        self.assertTrue(ignored(["abc/**"], "abc/x"))
        self.assertTrue(ignored(["abc/**"], "abc/x/y"))
        self.assertFalse(ignored(["abc/**"], "abcx"))

    def test_middle_double_asterisk_matches_zero_or_more_dirs(self):
        pattern = ["a/**/b"]
        self.assertTrue(ignored(pattern, "a/b"))
        self.assertTrue(ignored(pattern, "a/x/b"))
        self.assertTrue(ignored(pattern, "a/x/y/b"))
        self.assertFalse(ignored(pattern, "a/xb"))
        # The zero-dirs match also ignores directory a/b itself, so its
        # contents are ignored.
        self.assertTrue(ignored(pattern, "a/b/c"))

    def test_other_consecutive_asterisks_are_regular(self):
        # ``**log`` behaves like ``*log``: it matches any basename, and a
        # non-anchored pattern applies at every depth.
        self.assertTrue(ignored(["a**b"], "axxb"))
        self.assertFalse(ignored(["a**b"], "a/x/b"))
        self.assertTrue(ignored(["**log"], "applog"))
        self.assertTrue(ignored(["**log"], "x/applog"))


class OrderAndMiscTests(unittest.TestCase):
    def test_no_patterns_means_not_ignored(self):
        self.assertFalse(ignored([], "anything.txt"))

    def test_last_match_wins_for_files(self):
        patterns = ["!special.log", "*.log"]
        self.assertTrue(ignored(patterns, "special.log"))
        self.assertTrue(ignored(patterns, "normal.log"))

    def test_last_match_wins_for_dirs(self):
        patterns = ["logs", "!logs"]
        self.assertFalse(ignored(patterns, "logs", is_dir=True))
        self.assertFalse(ignored(patterns, "logs/x.txt"))
        self.assertTrue(ignored(["logs"], "logs/x.txt"))

    def test_dir_not_ignored_means_descendants_evaluated(self):
        patterns = ["logs/", "!logs", "keep.txt"]
        self.assertTrue(ignored(patterns, "logs/keep.txt"))
        self.assertFalse(ignored(patterns, "logs/other.txt"))
        self.assertTrue(ignored(["logs/", "!logs", "keep.txt", "*.bin"],
                                "logs/other.bin"))

    def test_deep_path_under_matching_name(self):
        self.assertTrue(ignored(["data"], "data/raw/v2/file.csv"))

    def test_anchored_dir_only_with_subtree_negation_limit(self):
        patterns = ["/temp/", "!/temp/sub/"]
        self.assertTrue(ignored(patterns, "temp/sub/a.txt"))

    def test_is_dir_only_affects_dir_only_patterns(self):
        self.assertTrue(ignored(["logs"], "logs", is_dir=True))
        self.assertTrue(ignored(["logs"], "logs", is_dir=False))
        self.assertTrue(ignored(["logs/"], "logs", is_dir=True))
        self.assertFalse(ignored(["logs/"], "logs", is_dir=False))


if __name__ == "__main__":
    unittest.main()
