import unittest

from ignore import ignored


class BasicTests(unittest.TestCase):
    def test_empty_and_comment_lines_match_nothing(self):
        self.assertFalse(ignored([], "anything"))
        self.assertFalse(ignored(["", "   "], "anything"))
        self.assertFalse(ignored(["# build output"], "build"))
        self.assertFalse(ignored(["", "  ", "# note"], "a/b/c"))

    def test_literal_name(self):
        self.assertTrue(ignored(["build"], "build"))
        self.assertTrue(ignored(["build"], "src/build"))
        self.assertTrue(ignored(["build"], "src/build/output.txt"))  # dir propagates
        self.assertFalse(ignored(["build"], "src/mybuild"))

    def test_leading_star_wildcard(self):
        self.assertTrue(ignored(["*.o"], "main.o"))
        self.assertTrue(ignored(["*.o"], "src/app/main.o"))
        self.assertFalse(ignored(["*.o"], "main.c"))

    def test_question_mark(self):
        self.assertTrue(ignored(["file?.txt"], "file1.txt"))
        self.assertFalse(ignored(["file?.txt"], "file10.txt"))
        self.assertFalse(ignored(["file?.txt"], "file.txt"))


class DirectoryPatternTests(unittest.TestCase):
    def test_trailing_slash_matches_directories_only(self):
        self.assertTrue(ignored(["build/"], "build", is_dir=True))
        self.assertFalse(ignored(["build/"], "build", is_dir=False))
        # pattern does not match the file itself, but the directory "build"
        # matches while walking down, so everything inside is ignored
        self.assertTrue(ignored(["build/"], "build/output.txt"))

    def test_trailing_slash_matches_at_any_level(self):
        self.assertTrue(ignored(["logs/"], "src/logs", is_dir=True))
        self.assertTrue(ignored(["logs/"], "a/b/logs/keep.txt"))
        self.assertFalse(ignored(["logs/"], "src/logs", is_dir=False))

    def test_anchored_directory_pattern(self):
        self.assertTrue(ignored(["/build/"], "build", is_dir=True))
        self.assertFalse(ignored(["/build/"], "src/build", is_dir=True))


class AnchoringTests(unittest.TestCase):
    def test_leading_slash_anchors_to_top(self):
        self.assertTrue(ignored(["/build"], "build"))
        self.assertFalse(ignored(["/build"], "src/build"))
        self.assertTrue(ignored(["/src/*.py"], "src/main.py"))
        self.assertFalse(ignored(["/src/*.py"], "src/app/main.py"))
        self.assertFalse(ignored(["/src/*.py"], "lib/src/main.py"))

    def test_middle_slash_anchors_to_top(self):
        self.assertTrue(ignored(["src/app"], "src/app"))
        self.assertFalse(ignored(["src/app"], "lib/src/app"))
        self.assertTrue(ignored(["src/app"], "src/app/main.py"))

    def test_unanchored_matches_any_level(self):
        self.assertTrue(ignored(["README"], "docs/README"))
        self.assertTrue(ignored(["*.log"], "deep/nested/x.log"))

    def test_wildcards_do_not_cross_slashes(self):
        self.assertTrue(ignored(["a/*"], "a/b"))
        # a/b is an excluded directory, so git never descends into it
        self.assertTrue(ignored(["a/*"], "a/b/c"))
        self.assertFalse(ignored(["a/*"], "x/a/b"))
        self.assertFalse(ignored(["*/x"], "a/b/x"))
        self.assertTrue(ignored(["*/x"], "b/x"))
        self.assertFalse(ignored(["a?c"], "a/c"))
        self.assertTrue(ignored(["a?c"], "abc"))


class NegationTests(unittest.TestCase):
    def test_last_matching_pattern_wins(self):
        self.assertFalse(ignored(["*.log", "!keep.log"], "keep.log"))
        self.assertTrue(ignored(["!keep.log", "*.log"], "keep.log"))
        self.assertTrue(ignored(["*.log", "!keep.log", "*.log"], "keep.log"))

    def test_negation_applies_at_any_level(self):
        self.assertFalse(ignored(["*.log", "!keep.log"], "dir/keep.log"))

    def test_negated_directory_reenables_children(self):
        self.assertFalse(ignored(["foo/", "!foo"], "foo/bar"))

    def test_cannot_reinclude_child_of_excluded_dir(self):
        self.assertTrue(ignored(["dir/", "!dir/child"], "dir/child"))
        self.assertTrue(ignored(["dir/", "!dir/child"], "dir/child/grand"))

    def test_gitignore_doc_example(self):
        patterns = ["/*", "!/foo", "foo/*", "!/foo/bar"]
        self.assertFalse(ignored(patterns, "foo"))
        self.assertTrue(ignored(patterns, "x"))
        self.assertFalse(ignored(patterns, "foo/bar"))
        self.assertTrue(ignored(patterns, "foo/other.txt"))
        self.assertFalse(ignored(patterns, "foo/bar/baz"))
        self.assertTrue(ignored(patterns, "foo/secret.log"))
        self.assertTrue(ignored(patterns, "x/y"))

    def test_reinclude_then_exclude_again(self):
        self.assertTrue(ignored(["a/*", "!a/b", "a/b/c"], "a/b/c"))
        self.assertFalse(ignored(["a/*", "!a/b", "a/b/c"], "a/b"))
        self.assertTrue(ignored(["a/*", "!a/b", "a/b/c"], "a/other"))


class DoubleAsteriskTests(unittest.TestCase):
    def test_leading_starstar_matches_all_directories(self):
        self.assertTrue(ignored(["**/foo"], "foo"))
        self.assertTrue(ignored(["**/foo"], "a/foo"))
        self.assertTrue(ignored(["**/foo"], "a/b/foo"))
        self.assertTrue(ignored(["**/foo"], "a/foo/b"))  # foo dir matches, propagates
        self.assertFalse(ignored(["**/foo"], "a/myfoo"))

    def test_trailing_starstar_matches_everything_inside(self):
        self.assertTrue(ignored(["abc/**"], "abc/x"))
        self.assertTrue(ignored(["abc/**"], "abc/x/y"))
        self.assertFalse(ignored(["abc/**"], "abc"))
        self.assertFalse(ignored(["abc/**"], "xabc/x"))

    def test_middle_starstar_matches_zero_or_more_dirs(self):
        self.assertTrue(ignored(["a/**/b"], "a/b"))
        self.assertTrue(ignored(["a/**/b"], "a/x/b"))
        self.assertTrue(ignored(["a/**/b"], "a/x/y/b"))
        self.assertFalse(ignored(["a/**/b"], "b/a/x"))
        self.assertFalse(ignored(["a/**/b"], "a/x/y"))
        self.assertTrue(ignored(["a/**/b/c"], "a/x/b/c"))

    def test_starstar_alone_matches_everything(self):
        self.assertTrue(ignored(["**"], "anything"))
        self.assertTrue(ignored(["**"], "a/b/c"))
        self.assertFalse(ignored(["**", "!keep"], "keep"))
        self.assertTrue(ignored(["**", "!keep"], "other"))

    def test_starstar_directory_pattern(self):
        self.assertTrue(ignored(["**/logs/"], "src/logs", is_dir=True))
        self.assertFalse(ignored(["**/logs/"], "src/logs", is_dir=False))
        self.assertTrue(ignored(["a/**/"], "a/x", is_dir=True))
        self.assertFalse(ignored(["a/**/"], "a/x", is_dir=False))


class CaseSensitivityTests(unittest.TestCase):
    def test_matching_is_case_sensitive(self):
        self.assertFalse(ignored(["*.LOG"], "x.log"))
        self.assertFalse(ignored(["Build/"], "build", is_dir=True))
        self.assertTrue(ignored(["Build/"], "Build", is_dir=True))


class EscapingTests(unittest.TestCase):
    def test_trailing_spaces_trimmed_unless_escaped(self):
        self.assertTrue(ignored(["foo   "], "foo"))
        self.assertFalse(ignored(["foo "], "foo "))
        self.assertTrue(ignored(["foo\\ "], "foo "))
        self.assertFalse(ignored(["foo\\ "], "foo"))
        self.assertTrue(ignored(["foo\\ "], "foo ", is_dir=False))

    def test_escaped_hash_is_not_a_comment(self):
        self.assertTrue(ignored(["\\#hash"], "#hash"))
        self.assertFalse(ignored(["\\#hash"], "hash"))

    def test_escaped_bang_is_not_negation(self):
        self.assertTrue(ignored(["\\!important"], "!important"))
        self.assertFalse(ignored(["\\!important"], "important"))

    def test_escaped_glob_characters(self):
        self.assertTrue(ignored(["\\*"], "*"))
        self.assertFalse(ignored(["\\*"], "x"))
        self.assertTrue(ignored(["a\\?b"], "a?b"))
        self.assertFalse(ignored(["a\\?b"], "axb"))
        self.assertTrue(ignored(["\\[bracket]"], "[bracket]"))
        self.assertFalse(ignored(["\\[bracket]"], "xbracket]"))

    def test_escaped_space_inside_name(self):
        self.assertTrue(ignored(["foo\\ bar.txt"], "foo bar.txt"))
        self.assertFalse(ignored(["foo\\ bar.txt"], "foobar.txt"))


class CharacterClassTests(unittest.TestCase):
    def test_ranges(self):
        self.assertTrue(ignored(["[abc].txt"], "a.txt"))
        self.assertFalse(ignored(["[abc].txt"], "d.txt"))
        self.assertTrue(ignored(["[a-c]x"], "bx"))
        self.assertFalse(ignored(["[a-c]x"], "dx"))

    def test_negated_class(self):
        self.assertTrue(ignored(["[!a]x"], "bx"))
        self.assertFalse(ignored(["[!a]x"], "ax"))

    def test_bracket_bracket(self):
        self.assertTrue(ignored(["[]]x"], "]x"))
        self.assertFalse(ignored(["[]]x"], "ax"))

    def test_unclosed_class_is_literal(self):
        self.assertTrue(ignored(["[abc"], "[abc"))


if __name__ == "__main__":
    unittest.main()
