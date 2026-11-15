import unittest

from ignore import ignored


class ExtensionAndNameTests(unittest.TestCase):
    def test_public_extension(self):
        self.assertTrue(ignored(["*.log"], "server.log"))
        self.assertFalse(ignored(["*.log"], "server.txt"))

    def test_extension_only_matches_one_component(self):
        self.assertFalse(ignored(["*.log"], "a/server.txt"))

    def test_star_does_not_cross_slashes(self):
        self.assertTrue(ignored(["build/*"], "build/x"))
        self.assertFalse(ignored(["build/*"], "build"))

    def test_question_mark(self):
        self.assertTrue(ignored(["file?.txt"], "file1.txt"))
        self.assertFalse(ignored(["file?.txt"], "file10.txt"))
        self.assertFalse(ignored(["file?.txt"], "file/.txt"))

    def test_case_sensitive(self):
        self.assertFalse(ignored(["*.LOG"], "a.log"))

    def test_star_matches_any_directory_level(self):
        self.assertTrue(ignored(["*.o"], "deep/nested/file.o"))


class CommentAndBlankTests(unittest.TestCase):
    def test_public(self):
        self.assertFalse(ignored(["# build output", ""], "build"))

    def test_comment_only_line(self):
        self.assertFalse(ignored(["# *.log"], "x.log"))

    def test_escaped_hash_is_literal(self):
        self.assertTrue(ignored([r"\#weird"], "#weird"))
        self.assertFalse(ignored([r"\#weird"], "weird"))


class NegationTests(unittest.TestCase):
    def test_public(self):
        self.assertFalse(ignored(["*.log", "!keep.log"], "keep.log"))

    def test_last_pattern_wins(self):
        self.assertTrue(ignored(["!keep.log", "*.log"], "keep.log"))

    def test_negation_needs_a_positive_match_before_it(self):
        self.assertFalse(ignored(["!keep.log"], "keep.log"))

    def test_negation_in_subdirectory(self):
        # `!keep.log` is not anchored, so it re-includes at any level.
        self.assertFalse(ignored(["*.log", "!keep.log"], "dir/keep.log"))

    def test_cannot_reinclude_under_excluded_directory(self):
        self.assertTrue(ignored(["build", "!build/keep.log"], "build/keep.log"))

    def test_can_reinclude_after_reincluding_the_directory(self):
        self.assertFalse(
            ignored(["build", "!build", "build/*", "!build/keep.log"], "build/keep.log")
        )


class AnchoringTests(unittest.TestCase):
    def test_leading_slash_anchors_to_root(self):
        self.assertTrue(ignored(["/build"], "build"))
        self.assertFalse(ignored(["/build"], "src/build"))

    def test_middle_slash_anchors_to_root(self):
        self.assertTrue(ignored(["src/*.py"], "src/app.py"))
        self.assertFalse(ignored(["src/*.py"], "lib/src/app.py"))

    def test_no_separator_matches_at_any_level(self):
        self.assertTrue(ignored(["build"], "a/b/build"))
        self.assertTrue(ignored(["build"], "build"))

    def test_trailing_slash_matches_directories_only(self):
        self.assertTrue(ignored(["build/"], "build", is_dir=True))
        self.assertFalse(ignored(["build/"], "build", is_dir=False))
        self.assertTrue(ignored(["build/"], "a/build", is_dir=True))
        self.assertTrue(ignored(["build/"], "build/x"))


class DoubleStarTests(unittest.TestCase):
    def test_leading_double_star(self):
        self.assertTrue(ignored(["**/foo"], "foo"))
        self.assertTrue(ignored(["**/foo"], "a/b/foo"))

    def test_trailing_double_star(self):
        self.assertTrue(ignored(["abc/**"], "abc/x"))
        self.assertTrue(ignored(["abc/**"], "abc/x/y"))
        self.assertFalse(ignored(["abc/**"], "abc"))

    def test_middle_double_star(self):
        self.assertTrue(ignored(["a/**/b"], "a/b"))
        self.assertTrue(ignored(["a/**/b"], "a/x/b"))
        self.assertTrue(ignored(["a/**/b"], "a/x/y/b"))

    def test_bare_double_star_matches_everything(self):
        self.assertTrue(ignored(["**"], "a/b/c.txt"))

    def test_double_star_inside_a_component_is_regular(self):
        self.assertTrue(ignored(["a**b"], "axb"))
        self.assertFalse(ignored(["a**b"], "a/x/b"))


class CharacterClassTests(unittest.TestCase):
    def test_range(self):
        self.assertTrue(ignored(["file[0-9].txt"], "file5.txt"))
        self.assertFalse(ignored(["file[0-9].txt"], "fileA.txt"))

    def test_negated_class(self):
        self.assertTrue(ignored(["file[!0-9].txt"], "fileA.txt"))
        self.assertFalse(ignored(["file[!0-9].txt"], "file5.txt"))

    def test_unterminated_class_is_literal(self):
        self.assertFalse(ignored(["file[.txt"], "fileA.txt"))
        self.assertTrue(ignored(["file[.txt"], "file[.txt"))


class EscapeTests(unittest.TestCase):
    def test_escaped_star_is_literal(self):
        self.assertTrue(ignored([r"\*.md"], "*.md"))
        self.assertFalse(ignored([r"\*.md"], "readme.md"))

    def test_trailing_space_is_stripped_unless_escaped(self):
        self.assertTrue(ignored(["foo   "], "foo"))
        self.assertTrue(ignored(["foo\\ "], "foo "))

    def test_escaped_question_mark(self):
        self.assertFalse(ignored([r"file\?.txt"], "file5.txt"))
        self.assertTrue(ignored([r"file\?.txt"], "file?.txt"))


class DirectoryExclusionTests(unittest.TestCase):
    def test_public_directory(self):
        self.assertFalse(ignored(["# build output", ""], "build"))

    def test_pattern_matching_directory_excludes_contents(self):
        self.assertTrue(ignored(["build"], "build/keep.log"))

    def test_dir_only_pattern_excludes_contents(self):
        self.assertTrue(ignored(["build/"], "build/x/y.log"))

    def test_ancestor_ignored_via_star(self):
        self.assertTrue(ignored(["*"], "a/b/c.log"))

    def test_reincluded_directory_file_decided_by_own_patterns(self):
        # The file `a` still matches `*`; the directory `a` is re-included.
        self.assertTrue(ignored(["*", "!*/"], "a"))
        self.assertFalse(ignored(["*", "!*/"], "a", is_dir=True))

    def test_reincluded_directory_children_still_matched(self):
        self.assertTrue(ignored(["*", "!*/"], "a/b"))


class MiscTests(unittest.TestCase):
    def test_no_patterns(self):
        self.assertFalse(ignored([], "anything"))

    def test_exact_name_matches_at_any_level(self):
        self.assertTrue(ignored(["README.md"], "README.md"))
        self.assertTrue(ignored(["README.md"], "docs/README.md"))

    def test_anchored_exact_in_subdir(self):
        self.assertTrue(ignored(["docs/README.md"], "docs/README.md"))
        self.assertFalse(ignored(["docs/README.md"], "README.md"))

    def test_all_zero_class_negation_form(self):
        self.assertTrue(ignored(["[a-c]x"], "bx"))
        self.assertFalse(ignored(["[a-c]x"], "dx"))


if __name__ == "__main__":
    unittest.main()
