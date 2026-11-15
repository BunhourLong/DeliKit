import unittest

from ignore import ignored


class ExtensionTests(unittest.TestCase):
    def test_unanchored_matches_at_any_depth(self):
        self.assertTrue(ignored(["*.log"], "server.log"))
        self.assertFalse(ignored(["*.log"], "server.txt"))
        self.assertTrue(ignored(["*.log"], "a/b/server.log"))
        self.assertFalse(ignored(["*.log"], "server.logx"))

    def test_case_sensitive(self):
        self.assertFalse(ignored(["*.LOG"], "x.log"))
        self.assertFalse(ignored(["Makefile"], "makefile"))


class SlashTests(unittest.TestCase):
    def test_star_does_not_cross_slash(self):
        self.assertTrue(ignored(["src/*"], "src/a.py"))
        # 'src/*' matches the directory src/a, and git does not descend into
        # excluded directories, so src/a/b.py is ignored too.
        self.assertTrue(ignored(["src/*"], "src/a/b.py"))
        # A star inside the last segment cannot swallow a slash.
        self.assertFalse(ignored(["src/*.py"], "src/a/b.py"))
        self.assertFalse(ignored(["a?c"], "a/c"))

    def test_patterns_with_slash_are_anchored(self):
        self.assertTrue(ignored(["src/app.py"], "src/app.py"))
        self.assertFalse(ignored(["src/app.py"], "src/lib/app.py"))
        self.assertFalse(ignored(["src/app.py"], "app.py"))

    def test_leading_slash_anchors(self):
        self.assertTrue(ignored(["/main.py"], "main.py"))
        self.assertFalse(ignored(["/main.py"], "src/main.py"))

    def test_no_slash_matches_any_depth(self):
        self.assertTrue(ignored(["main.py"], "src/main.py"))
        self.assertTrue(ignored(["tmp"], "a/b/tmp"))


class TrailingSlashTests(unittest.TestCase):
    def test_dir_only_pattern(self):
        self.assertTrue(ignored(["build/"], "build", is_dir=True))
        self.assertFalse(ignored(["build/"], "build", is_dir=False))
        self.assertTrue(ignored(["build/"], "build/sub"))
        self.assertTrue(ignored(["logs/"], "x/y/logs", is_dir=True))
        self.assertFalse(ignored(["logs/"], "x/y/logs", is_dir=False))

    def test_pattern_without_trailing_slash_matches_files_and_dirs(self):
        self.assertTrue(ignored(["build"], "build", is_dir=False))
        self.assertTrue(ignored(["build"], "build", is_dir=True))


class DoubleStarTests(unittest.TestCase):
    def test_leading_double_star(self):
        self.assertTrue(ignored(["**/foo"], "foo"))
        self.assertTrue(ignored(["**/foo"], "a/foo"))
        self.assertTrue(ignored(["**/foo"], "a/b/foo"))
        self.assertFalse(ignored(["**/foo"], "a/food"))

    def test_trailing_double_star(self):
        self.assertTrue(ignored(["foo/**"], "foo/bar"))
        self.assertTrue(ignored(["foo/**"], "foo/bar/baz"))
        self.assertFalse(ignored(["foo/**"], "foo"))
        self.assertTrue(ignored(["a/**/c/**"], "a/b/c/d/e"))

    def test_middle_double_star(self):
        self.assertTrue(ignored(["a/**/b"], "a/b"))
        self.assertTrue(ignored(["a/**/b"], "a/x/b"))
        self.assertTrue(ignored(["a/**/b"], "a/x/y/b"))
        self.assertFalse(ignored(["a/**/b"], "a"))

    def test_double_star_with_wildcard_segment(self):
        self.assertTrue(ignored(["**/*.tmp"], "x.tmp"))
        self.assertTrue(ignored(["**/*.tmp"], "a/x.tmp"))

    def test_bare_double_star_is_regular_asterisks(self):
        # '**' outside its three documented positions acts like '*'.
        # It contains no '/', so like any slash-free pattern it is matched
        # against the basename at any depth -- it matches everything.
        self.assertTrue(ignored(["**"], "a"))
        self.assertTrue(ignored(["**"], "a/b"))
        # But '**' glued into a segment behaves like a single '*'.
        self.assertTrue(ignored(["a**b"], "axb"))
        self.assertFalse(ignored(["a**b"], "a/b"))

    def test_leading_double_star_as_prefix(self):
        self.assertTrue(ignored(["**/logs/**"], "logs/x"))
        self.assertTrue(ignored(["**/logs/**"], "a/logs/x/y"))
        self.assertFalse(ignored(["**/logs/**"], "logs"))


class NegationTests(unittest.TestCase):
    def test_basic_negation(self):
        self.assertFalse(ignored(["*.log", "!keep.log"], "keep.log"))
        self.assertTrue(ignored(["*.log", "!keep.log"], "other.log"))

    def test_last_match_wins(self):
        self.assertTrue(ignored(["!keep.log", "*.log"], "keep.log"))

    def test_negation_unanchored_at_depth(self):
        self.assertFalse(ignored(["*.log", "!important/*.log"], "important/debug.log"))
        self.assertTrue(
            ignored(["*.log", "!important/*.log"], "important/sub/debug.log")
        )

    def test_negation_cannot_reinclude_under_excluded_dir(self):
        self.assertTrue(ignored(["logs/", "!logs/keep.log"], "logs/keep.log"))
        self.assertTrue(ignored(["logs/", "!logs/keep.log"], "logs/x/y.log"))

    def test_negation_of_directory_after_wildcard(self):
        patterns = ["src/*", "!src/app"]
        self.assertFalse(ignored(patterns, "src/app", is_dir=True))
        self.assertFalse(ignored(patterns, "src/app/main.py"))
        self.assertTrue(ignored(patterns, "src/lib/x.py"))

    def test_negation_of_file_under_excluded_directory(self):
        patterns = ["src/*", "!src/app/main.py"]
        # src/app itself is excluded by src/*, so git never descends into it
        # and the negation of the file cannot take effect.
        self.assertTrue(ignored(patterns, "src/app/main.py"))

    def test_negation_of_dir_only_pattern(self):
        patterns = ["logs/*", "!logs/keep/"]
        self.assertFalse(ignored(patterns, "logs/keep", is_dir=True))
        self.assertFalse(ignored(patterns, "logs/keep/a.txt"))
        self.assertTrue(ignored(patterns, "logs/other", is_dir=True))
        self.assertTrue(ignored(patterns, "logs/other/a.txt"))

    def test_excluded_dir_shadows_negation_for_descendants(self):
        patterns = ["build/", "!build/a"]
        self.assertTrue(ignored(patterns, "build/a"))
        self.assertTrue(ignored(patterns, "build/a/b/c.txt"))

    def test_directory_excluded_by_deep_pattern(self):
        self.assertTrue(ignored(["src/app"], "src/app/main.py"))
        self.assertTrue(ignored(["src/app"], "src/app", is_dir=True))
        self.assertFalse(ignored(["src/app"], "src/lib/main.py"))


class CommentBlankTests(unittest.TestCase):
    def test_comment_lines_are_ignored(self):
        self.assertFalse(ignored(["# *.log"], "x.log"))
        self.assertFalse(ignored(["# build output"], "build"))

    def test_blank_lines_are_ignored(self):
        self.assertFalse(ignored([""], "build"))
        self.assertFalse(ignored(["   "], "build"))
        self.assertFalse(ignored(["", "", "   "], "x.log"))

    def test_escaped_hash_is_literal(self):
        self.assertTrue(ignored(["\\#file"], "#file"))
        self.assertFalse(ignored(["\\#file"], "file"))

    def test_escaped_bang_is_literal(self):
        self.assertTrue(ignored(["\\!important"], "!important"))
        # A real '!' negates instead.
        self.assertFalse(
            ignored(["*.tmp", "!important.tmp", "!keep"], "important.tmp")
        )


class EscapeTests(unittest.TestCase):
    def test_trailing_spaces_trimmed(self):
        self.assertTrue(ignored(["foo   "], "foo"))
        self.assertFalse(ignored(["foo   "], "foo  "))

    def test_escaped_trailing_space_kept(self):
        self.assertTrue(ignored(["foo\\ "], "foo "))
        self.assertFalse(ignored(["foo\\ "], "foo"))

    def test_escaped_wildcards_are_literal(self):
        self.assertTrue(ignored(["\\*.py"], "*.py"))
        self.assertFalse(ignored(["\\*.py"], "x.py"))
        self.assertTrue(ignored(["a\\?b"], "a?b"))
        self.assertFalse(ignored(["a\\?b"], "axb"))


class QuestionAndClassTests(unittest.TestCase):
    def test_question_mark(self):
        self.assertTrue(ignored(["file?.txt"], "file1.txt"))
        self.assertFalse(ignored(["file?.txt"], "file12.txt"))

    def test_character_class(self):
        self.assertTrue(ignored(["[abc].py"], "b.py"))
        self.assertFalse(ignored(["[abc].py"], "d.py"))

    def test_negated_character_class(self):
        self.assertTrue(ignored(["[!a].py"], "b.py"))
        self.assertFalse(ignored(["[!a].py"], "a.py"))

    def test_class_range(self):
        self.assertTrue(ignored(["[a-c].py"], "b.py"))
        self.assertFalse(ignored(["[a-c].py"], "d.py"))


class IsDirTests(unittest.TestCase):
    def test_dir_only_with_is_dir_flag(self):
        self.assertFalse(ignored(["tmp/"], "tmp", is_dir=False))
        self.assertTrue(ignored(["tmp/"], "tmp", is_dir=True))

    def test_is_dir_for_nested_path(self):
        # Intermediates are always directories.
        self.assertTrue(ignored(["a/"], "a/b", is_dir=False))
        self.assertFalse(ignored(["b/"], "a/b", is_dir=False))

    def test_double_star_dir_only(self):
        self.assertTrue(ignored(["**/tmp/"], "x/tmp", is_dir=True))
        self.assertFalse(ignored(["**/tmp/"], "x/tmp", is_dir=False))
        self.assertTrue(ignored(["**/tmp/"], "tmp/tmp2", is_dir=True))


class IgnoredDirectoryTests(unittest.TestCase):
    def test_everything_under_ignored_dir(self):
        self.assertTrue(ignored(["build/"], "build/x/y/z.txt"))

    def test_negation_cannot_save_deep_descendant(self):
        patterns = ["build/", "!build/x/y/z.txt"]
        self.assertTrue(ignored(patterns, "build/x/y/z.txt"))
        self.assertTrue(ignored(patterns, "build/x", is_dir=True))

    def test_reinclusion_of_directory_reinstates_descendants(self):
        patterns = ["logs/*", "!logs/keep"]
        self.assertFalse(ignored(patterns, "logs/keep/draft.txt"))
        self.assertTrue(ignored(patterns, "logs/other/draft.txt"))

    def test_ignored_file_directory(self):
        # '*.log' also matches directories named *.log.
        self.assertTrue(ignored(["*.log"], "x.log/sub.txt"))


class MixedTests(unittest.TestCase):
    def test_typical_python_project(self):
        patterns = [
            "# comments and caches",
            "",
            "__pycache__/",
            "*.pyc",
            "/build/",
            "secret.txt",
            "!keep/secret.txt",
        ]
        self.assertTrue(ignored(patterns, "app/__pycache__/x.pyc"))
        self.assertTrue(ignored(patterns, "build/obj/main.o"))
        self.assertTrue(ignored(patterns, "build", is_dir=True))
        self.assertTrue(ignored(patterns, "secret.txt"))
        self.assertTrue(ignored(patterns, "sub/secret.txt"))
        self.assertFalse(ignored(patterns, "keep/secret.txt"))
        self.assertFalse(ignored(patterns, "app/main.py"))

    def test_empty_patterns_ignore_nothing(self):
        self.assertFalse(ignored([], "anything"))
        self.assertFalse(ignored([], "a/b/c"))


if __name__ == "__main__":
    unittest.main()
