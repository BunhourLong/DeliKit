"""Tests for ignore.ignored, demonstrating gitignore PATTERN FORMAT behaviour."""

import unittest

from ignore import ignored


class Basics(unittest.TestCase):
    def test_empty_patterns_never_ignore(self):
        self.assertFalse(ignored([], "anything.txt"))
        self.assertFalse(ignored([], "a/b/c"))

    def test_literal_name(self):
        self.assertTrue(ignored(["debug.log"], "debug.log"))
        self.assertFalse(ignored(["debug.log"], "debug.log2"))

    def test_pattern_matches_at_any_depth_when_unanchored(self):
        self.assertTrue(ignored(["debug.log"], "src/debug.log"))
        self.assertTrue(ignored(["debug.log"], "src/app/debug.log"))

    def test_case_sensitive(self):
        self.assertFalse(ignored(["debug.log"], "DEBUG.LOG"))
        self.assertFalse(ignored(["Readme"], "readme"))

    def test_star_does_not_cross_slash(self):
        self.assertTrue(ignored(["Documentation/*.c"], "Documentation/foo.c"))
        self.assertFalse(ignored(["Documentation/*.c"], "Documentation/sub/foo.c"))
        self.assertFalse(ignored(["Documentation/*.c"], "other/foo.c"))

    def test_question_mark(self):
        self.assertTrue(ignored(["log?.txt"], "log1.txt"))
        self.assertTrue(ignored(["log?.txt"], "logA.txt"))
        self.assertFalse(ignored(["log?.txt"], "log10.txt"))
        self.assertFalse(ignored(["log?.txt"], "log/x.txt"))

    def test_character_classes(self):
        self.assertTrue(ignored(["file[0-9].txt"], "file3.txt"))
        self.assertFalse(ignored(["file[0-9].txt"], "fileX.txt"))
        self.assertFalse(ignored(["file[0-9].txt"], "file33.txt"))
        self.assertTrue(ignored(["file[!0-9].txt"], "fileX.txt"))
        self.assertFalse(ignored(["file[!0-9].txt"], "file3.txt"))

    def test_multiple_patterns_last_match_wins(self):
        self.assertFalse(ignored(["*.log", "!keep.log"], "keep.log"))
        # A later ignore pattern overrides an earlier negation.
        self.assertTrue(ignored(["!keep.log", "*.log"], "keep.log"))


class CommentsAndBlankLines(unittest.TestCase):
    def test_blank_line(self):
        self.assertFalse(ignored([""], "build"))

    def test_whitespace_only_line(self):
        self.assertFalse(ignored(["   "], "build"))

    def test_comment_line(self):
        self.assertFalse(ignored(["# build output"], "build"))

    def test_escaped_hash_is_literal(self):
        self.assertTrue(ignored(["\\#weird"], "#weird"))

    def test_trailing_spaces_are_stripped(self):
        self.assertTrue(ignored(["build   "], "build"))

    def test_escaped_trailing_space_is_literal(self):
        self.assertTrue(ignored(["name\\ "], "name "))


class Negation(unittest.TestCase):
    def test_negation_reincludes(self):
        self.assertFalse(ignored(["*.log", "!keep.log"], "keep.log"))
        self.assertTrue(ignored(["*.log", "!keep.log"], "other.log"))

    def test_later_pattern_wins_over_negation(self):
        self.assertTrue(ignored(["*.log", "!keep.log", "keep.log"], "keep.log"))

    def test_negation_of_pattern_at_deeper_level(self):
        self.assertFalse(ignored(["*.log", "!keep.log"], "src/keep.log"))

    def test_cannot_reinclude_under_excluded_directory(self):
        self.assertTrue(ignored(["build/", "!build/keep.py"], "build/keep.py"))
        self.assertTrue(ignored(["build/", "!build/keep.py"], "build/sub/keep.py"))

    def test_reinclude_directory_when_parent_not_excluded(self):
        patterns = ["foo/*", "!foo/bar"]
        self.assertFalse(ignored(patterns, "foo/bar"))
        self.assertFalse(ignored(patterns, "foo/bar", is_dir=True))
        self.assertFalse(ignored(patterns, "foo/bar/baz"))
        self.assertTrue(ignored(patterns, "foo/other"))
        self.assertTrue(ignored(patterns, "foo/other/deep"))


class DirectoryPatterns(unittest.TestCase):
    def test_trailing_slash_matches_only_directories(self):
        self.assertTrue(ignored(["build/"], "build", is_dir=True))
        self.assertFalse(ignored(["build/"], "build", is_dir=False))
        self.assertTrue(ignored(["build/"], "src/build", is_dir=True))

    def test_trailing_slash_applies_to_contents(self):
        self.assertTrue(ignored(["build/"], "build/output.o"))
        self.assertTrue(ignored(["build/"], "src/build/output.o"))

    def test_name_pattern_matches_directories_too(self):
        self.assertTrue(ignored(["build"], "src/build/output.o"))

    def test_directory_exclusion_by_name_pattern(self):
        self.assertTrue(ignored(["node_modules"], "node_modules", is_dir=True))
        self.assertTrue(ignored(["node_modules"], "node_modules/package.json"))


class Anchoring(unittest.TestCase):
    def test_leading_slash_anchors_to_top(self):
        self.assertTrue(ignored(["/build"], "build"))
        self.assertFalse(ignored(["/build"], "src/build"))

    def test_middle_slash_anchors_to_top(self):
        self.assertTrue(ignored(["src/app"], "src/app"))
        self.assertFalse(ignored(["src/app"], "lib/src/app"))

    def test_anchored_directory_pattern(self):
        self.assertTrue(ignored(["/src/tmp/"], "src/tmp/x.o"))
        self.assertFalse(ignored(["/src/tmp/"], "other/src/tmp/x.o"))


class DoubleAsterisk(unittest.TestCase):
    def test_leading_doublestar_slash(self):
        self.assertTrue(ignored(["**/foo"], "foo"))
        self.assertTrue(ignored(["**/foo"], "a/foo"))
        self.assertTrue(ignored(["**/foo"], "a/b/foo"))

    def test_trailing_slash_doublestar(self):
        self.assertTrue(ignored(["abc/**"], "abc/x"))
        self.assertTrue(ignored(["abc/**"], "abc/x/y"))
        self.assertFalse(ignored(["abc/**"], "abc"))
        self.assertFalse(ignored(["abc/**"], "other/abc/x"))

    def test_middle_slash_doublestar_slash(self):
        self.assertTrue(ignored(["a/**/b"], "a/b"))
        self.assertTrue(ignored(["a/**/b"], "a/x/b"))
        self.assertTrue(ignored(["a/**/b"], "a/x/y/b"))
        self.assertFalse(ignored(["a/**/b"], "a/bb/c"))
        # "a/**/b" matches the directory a/b itself, so its contents are
        # excluded too.
        self.assertTrue(ignored(["a/**/b"], "a/b/c"))
        self.assertFalse(ignored(["a/**/b"], "x/a/b"))

    def test_doublestar_then_pattern(self):
        self.assertTrue(ignored(["**/logs/**"], "logs/latest.txt"))
        self.assertTrue(ignored(["**/logs/**"], "a/logs/2026/latest.txt"))
        self.assertFalse(ignored(["**/logs/**"], "a/logs"))


class Escapes(unittest.TestCase):
    def test_escaped_star_is_literal(self):
        self.assertTrue(ignored(["\\*.c"], "*.c"))
        self.assertFalse(ignored(["\\*.c"], "foo.c"))

    def test_escaped_bang_is_literal(self):
        self.assertTrue(ignored(["\\!important"], "!important"))

    def test_escaped_hash_mid_pattern(self):
        self.assertTrue(ignored(["foo\\#bar"], "foo#bar"))


class IsDirFlag(unittest.TestCase):
    def test_file_path_with_dir_only_pattern(self):
        self.assertFalse(ignored(["build/"], "build"))

    def test_dir_path_with_file_pattern(self):
        self.assertTrue(ignored(["build"], "build", is_dir=True))

    def test_parents_are_always_directories(self):
        # "build" is a parent directory of build/output.o regardless of is_dir.
        self.assertTrue(ignored(["build/"], "build/output.o", is_dir=False))


class Realistic(unittest.TestCase):
    PATTERNS = [
        "# Backup config",
        "",
        "*.pyc",
        "__pycache__/",
        "*.log",
        "!logs/",
        "logs/*.log",
        "tmp/**",
        "!tmp/keep/",
        "*.tmp",
        "node_modules/",
    ]

    def test_mixed_rule_set(self):
        p = self.PATTERNS
        self.assertTrue(ignored(p, "main.pyc"))
        self.assertTrue(ignored(p, "pkg/main.pyc"))
        self.assertTrue(ignored(p, "pkg/__pycache__/main.pyc"))
        self.assertFalse(ignored(p, "pkg/main.py"))
        self.assertTrue(ignored(p, "run.log"))
        self.assertTrue(ignored(p, "logs/run.log"))
        # !logs/ re-includes the directory, but logs/*.log ignores log files
        # directly inside it; the nested one is ignored via "*.log" instead.
        self.assertFalse(ignored(p, "logs", is_dir=True))
        self.assertFalse(ignored(p, "logs", is_dir=False))
        self.assertTrue(ignored(p, "logs/2026/run.log"))
        self.assertTrue(ignored(p, "tmp/junk"))
        self.assertTrue(ignored(p, "tmp/sub/junk"))
        self.assertTrue(ignored(p, "node_modules", is_dir=True))
        self.assertTrue(ignored(p, "node_modules/lib/index.js"))
        self.assertFalse(ignored(p, "src/index.js"))


if __name__ == "__main__":
    unittest.main()
