"""Tests for the .gitignore rule engine in ignore.py."""

import unittest

from ignore import ignored


class ExtensionAndWildcards(unittest.TestCase):
    def test_star_matches_one_path_segment(self):
        self.assertTrue(ignored(["*.log"], "server.log"))
        self.assertFalse(ignored(["*.log"], "server.txt"))
        self.assertTrue(ignored(["*.log"], "deep/dir/server.log"))
        self.assertFalse(ignored(["*.log"], "deep/dir/server.log.old"))

    def test_star_never_crosses_slashes(self):
        self.assertFalse(ignored(["a*c"], "a/x/c"))

    def test_question_mark(self):
        self.assertTrue(ignored(["file?.txt"], "file1.txt"))
        self.assertFalse(ignored(["file?.txt"], "file10.txt"))
        self.assertFalse(ignored(["file?.txt"], "file/.txt"))

    def test_pattern_matches_at_any_level_when_unanchored(self):
        self.assertTrue(ignored(["temp.bin"], "a/b/temp.bin"))
        self.assertTrue(ignored(["temp.bin"], "temp.bin"))

    def test_directory_part_anchors_when_pattern_has_slash(self):
        self.assertTrue(ignored(["src/*.py"], "src/main.py"))
        self.assertFalse(ignored(["src/*.py"], "src/app/main.py"))
        self.assertFalse(ignored(["src/*.py"], "other/src/main.py"))

    def test_leading_slash_anchors_at_top(self):
        self.assertTrue(ignored(["/build"], "build"))
        self.assertFalse(ignored(["/build"], "x/build"))

    def test_case_sensitivity(self):
        self.assertFalse(ignored(["README"], "readme"))
        self.assertFalse(ignored(["[A-Z].txt"], "a.txt"))
        self.assertTrue(ignored(["[A-Z].txt"], "A.txt"))

    def test_char_classes(self):
        self.assertTrue(ignored(["[abc].txt"], "b.txt"))
        self.assertFalse(ignored(["[abc].txt"], "d.txt"))
        self.assertTrue(ignored(["[a-c].txt"], "b.txt"))
        self.assertTrue(ignored(["[!a].txt"], "b.txt"))
        self.assertFalse(ignored(["[!a].txt"], "a.txt"))
        self.assertTrue(ignored(["[a-z0-9]"], "5"))
        self.assertFalse(ignored(["[a-z0-9]"], "/"))

    def test_posix_class(self):
        self.assertTrue(ignored(["[[:digit:]].txt"], "7.txt"))
        self.assertFalse(ignored(["[[:digit:]].txt"], "a.txt"))
        # malformed class name never matches
        self.assertFalse(ignored(["[[:nope:]]"], "a"))


class DoubleAsterisk(unittest.TestCase):
    def test_leading_starstar(self):
        self.assertTrue(ignored(["**/temp"], "temp"))
        self.assertTrue(ignored(["**/temp"], "a/b/temp"))
        # The directory "temp" itself is matched, so everything below it is
        # ignored too; "temp2" is a different name and is not.
        self.assertTrue(ignored(["**/temp"], "temp/inside"))
        self.assertFalse(ignored(["**/temp"], "temp2"))

    def test_leading_starstar_then_dirs(self):
        pattern = "**/foo/bar"
        self.assertTrue(ignored([pattern], "foo/bar"))
        self.assertTrue(ignored([pattern], "x/y/foo/bar"))
        self.assertFalse(ignored([pattern], "foo/x/bar"))

    def test_trailing_starstar_matches_everything_inside(self):
        self.assertTrue(ignored(["logs/**"], "logs/a/b"))
        self.assertTrue(ignored(["logs/**"], "logs/a"))
        self.assertFalse(ignored(["logs/**"], "logs"))
        self.assertFalse(ignored(["logs/**"], "x/logs/a"))

    def test_middle_starstar_matches_zero_or_more_dirs(self):
        pattern = "a/**/b"
        self.assertTrue(ignored([pattern], "a/b"))
        self.assertTrue(ignored([pattern], "a/x/b"))
        self.assertTrue(ignored([pattern], "a/x/y/b"))
        # "a/b" is a matched directory, so its children are ignored as well.
        self.assertTrue(ignored([pattern], "a/b/c"))
        self.assertFalse(ignored([pattern], "a/bb/c"))
        self.assertFalse(ignored([pattern], "x/a/b"))

    def test_other_consecutive_asterisks_are_regular(self):
        self.assertFalse(ignored(["a**b"], "a/x/b"))
        self.assertTrue(ignored(["a**b"], "aXXb"))


class Directories(unittest.TestCase):
    def test_trailing_slash_matches_directories_only(self):
        self.assertTrue(ignored(["build/"], "build", is_dir=True))
        self.assertFalse(ignored(["build/"], "build", is_dir=False))
        self.assertTrue(ignored(["build/"], "a/build", is_dir=True))
        self.assertFalse(ignored(["build/"], "a/build", is_dir=False))

    def test_plain_pattern_matches_files_and_directories(self):
        self.assertTrue(ignored(["build"], "build", is_dir=True))
        self.assertTrue(ignored(["build"], "build", is_dir=False))

    def test_ignored_directory_ignores_everything_below(self):
        self.assertTrue(ignored(["node_modules"], "a/node_modules/b/c.js"))
        self.assertTrue(ignored(["node_modules"], "node_modules/x.js"))

    def test_directory_from_anchored_pattern(self):
        self.assertTrue(ignored(["/build"], "build/x.js"))

    def test_deep_path_inside_matched_directory(self):
        self.assertTrue(ignored(["assets/*"], "assets/deep/keep.png"))

    def test_dir_only_pattern_deeper_in_tree(self):
        self.assertTrue(ignored(["foo/"], "x/y/foo", is_dir=True))


class CommentsAndEscapes(unittest.TestCase):
    def test_comments_and_blank_lines(self):
        self.assertFalse(ignored(["# build output", ""], "build"))

    def test_escaped_hash(self):
        self.assertTrue(ignored(["\\#notcomment"], "#notcomment"))

    def test_escaped_bang(self):
        self.assertTrue(ignored(["\\!important.txt"], "!important.txt"))
        self.assertFalse(ignored(["!important.txt"], "!important.txt"))

    def test_escaped_star_is_literal(self):
        self.assertTrue(ignored(["\\*.md"], "*.md"))
        self.assertFalse(ignored(["\\*.md"], "readme.md"))

    def test_escaped_slash_and_backslash(self):
        self.assertTrue(ignored(["a\\/b"], "a/b"))
        self.assertTrue(ignored(["a\\\\b"], "a\\b"))

    def test_trailing_spaces_are_dropped(self):
        self.assertTrue(ignored(["foo   "], "foo"))
        self.assertFalse(ignored(["foo   "], "foo "))

    def test_escaped_trailing_space_is_kept(self):
        self.assertTrue(ignored(["foo\\ "], "foo "))

    def test_trailing_backslash_never_matches(self):
        self.assertFalse(ignored(["foo\\"], "foo"))
        self.assertFalse(ignored(["foo\\"], "foo\\"))


class Negation(unittest.TestCase):
    def test_last_matching_pattern_wins(self):
        self.assertFalse(ignored(["*.log", "!keep.log"], "keep.log"))
        self.assertTrue(ignored(["*.log", "!keep.log"], "other.log"))

    def test_reincluded_then_excluded_again(self):
        self.assertTrue(ignored(["!*.log", "*.log"], "keep.log"))

    def test_negation_only_applies_when_pattern_matches(self):
        # A lone negation never ignores anything by itself.
        self.assertFalse(ignored(["!keep.log"], "other.log"))

    def test_directory_negation_order(self):
        # '!build/' re-includes the directory, so the last matching pattern
        # ('!build/') wins and the directory is not ignored.
        self.assertFalse(ignored(["build", "!build/"], "build", is_dir=True))
        self.assertTrue(ignored(["!build/", "build"], "build", is_dir=True))

    def test_cannot_reinclude_under_excluded_directory(self):
        self.assertTrue(ignored(["build/", "!build/keep.txt"], "build/keep.txt"))

    def test_can_reinclude_when_only_contents_were_excluded(self):
        self.assertFalse(
            ignored(["build/**", "!build/keep.txt"], "build/keep.txt"))
        self.assertTrue(
            ignored(["build/**", "!build/keep.txt"], "build/other.txt"))

    def test_reinclude_within_one_level(self):
        self.assertFalse(
            ignored(["assets/*", "!assets/keep.png"], "assets/keep.png"))

    def test_negation_after_excluded_ancestor_has_no_effect(self):
        self.assertTrue(
            ignored(["work/", "!work/notes.txt"], "work/notes.txt"))

    def test_negated_directory_only_pattern_ignores_files(self):
        # '!build/' does not re-include a *file* named build.
        self.assertTrue(
            ignored(["build", "!build/"], "build", is_dir=False))


class Anchoring(unittest.TestCase):
    def test_anchored_pattern_does_not_match_lower_down(self):
        self.assertTrue(ignored(["docs/x.md"], "docs/x.md"))
        self.assertFalse(ignored(["docs/x.md"], "a/docs/x.md"))

    def test_pattern_with_middle_slash_anchored(self):
        self.assertTrue(ignored(["doc/frotz/"], "doc/frotz", is_dir=True))
        self.assertFalse(ignored(["doc/frotz/"], "a/doc/frotz", is_dir=True))

    def test_leading_starstar_pattern_is_anchored_as_a_whole(self):
        self.assertTrue(ignored(["/foo/**"], "foo/bar"))
        self.assertFalse(ignored(["/foo/**"], "a/foo/bar"))


if __name__ == "__main__":
    unittest.main()
