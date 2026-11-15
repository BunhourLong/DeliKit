"""Held-out suite for the ignore task. Every expected answer was produced by
`git check-ignore` (git 2.54.0) on a real tree; see gen/ignore_cases.py."""
import json
import unittest

from ignore import ignored

CASES = json.loads(r'''[["comments_and_blank", ["# notes", "", "notes", "\\#hash"], [["notes", false, true], ["# notes", false, false], ["#hash", false, true], ["hash", false, false]]], ["basename_any_level", ["*.log", "tmp"], [["a.log", false, true], ["x/y/z.log", false, true], ["a.log.txt", false, false], ["x/tmp", false, true], ["x/tmp/f", false, true], ["tmpx", false, false]]], ["star_stays_in_segment", ["src/*.c"], [["src/a.c", false, true], ["src/sub/a.c", false, false], ["lib/src/a.c", false, false]]], ["middle_slash_anchors", ["doc/frotz", "a/b"], [["doc/frotz", false, true], ["x/doc/frotz", false, false], ["a/b", true, true], ["a/b/c", false, true], ["z/a/b", false, false]]], ["leading_slash", ["/todo", "/out/*.o"], [["todo", false, true], ["x/todo", false, false], ["out/a.o", false, true], ["x/out/a.o", false, false], ["out/d/a.o", false, false]]], ["trailing_slash_dir_only", ["build/", "x/cache/"], [["build", true, true], ["build", false, false], ["build/a.o", false, true], ["lib/build", true, true], ["lib/build/a.o", false, true], ["lib/build", false, false], ["x/cache", true, true], ["y/x/cache", true, false], ["x/cache/f", false, true]]], ["leading_double_star", ["**/gen", "**/a/b"], [["gen", false, true], ["x/gen", false, true], ["x/y/gen/f", false, true], ["a/b", false, true], ["x/a/b", false, true], ["a/x/b", false, false]]], ["trailing_double_star", ["abc/**"], [["abc", true, false], ["abc/f", false, true], ["abc/d/f", false, true], ["x/abc/f", false, false]]], ["middle_double_star", ["a/**/b", "x/**/*.py"], [["a/b", false, true], ["a/c/b", false, true], ["a/c/d/b", false, true], ["z/a/b", false, false], ["x/m.py", false, true], ["x/p/q/m.py", false, true], ["ab", false, false]]], ["double_star_inside_word", ["a**b", "c/**d"], [["ab", false, true], ["axxb", false, true], ["ax/yb", false, false], ["c/d", false, true], ["c/xd", false, true], ["c/x/d", false, false]]], ["negation_order", ["*.log", "!keep.log", "debug/keep.log"], [["a.log", false, true], ["keep.log", false, false], ["x/keep.log", false, false], ["debug/keep.log", false, true]]], ["negation_then_ignored_again", ["!a.txt", "*.txt"], [["a.txt", false, true], ["b.txt", false, true]]], ["parent_excluded", ["logs/", "!logs/keep.txt", "!*.md"], [["logs/keep.txt", false, true], ["logs/x/readme.md", false, true], ["logs", true, true], ["readme.md", false, false]]], ["parent_contents_excluded", ["logs/*", "!logs/keep.txt", "!logs/sub/"], [["logs/keep.txt", false, false], ["logs/other.txt", false, true], ["logs", true, false], ["logs/sub", true, false], ["logs/sub/f", false, false], ["logs/sub2/f", false, true]]], ["whitelist", ["/*", "!/src/", "/src/*", "!/src/keep.py"], [["readme", false, true], ["src", true, false], ["src/keep.py", false, false], ["src/drop.py", false, true], ["other", true, true], ["other/f", false, true], ["src/d/keep.py", false, true]]], ["question_and_class", ["file?.txt", "[0-9]*.md", "[!a-c]x", "v[1-3].?"], [["file1.txt", false, true], ["file.txt", false, false], ["file12.txt", false, false], ["d/file/.txt", false, false], ["1a.md", false, true], ["a1.md", false, false], ["dx", false, true], ["bx", false, false], ["v2.0", false, true], ["v4.0", false, false]]], ["trailing_spaces", ["foo  ", "bar\\ ", "baz\\  "], [["foo", false, true], ["foo  ", false, false], ["bar ", false, true], ["bar", false, false], ["baz ", false, true], ["baz  ", false, false]]], ["escapes", ["\\!important", "a\\*b", "\\[x\\]"], [["!important", false, true], ["important", false, false], ["a*b", false, true], ["axb", false, false], ["[x]", false, true], ["x", false, false]]], ["dotfiles", ["*", "!.keep", ".*rc"], [[".env", false, true], [".keep", false, false], ["d/.keep", false, true], ["plain", false, true], [".bashrc", false, true]]], ["dir_pattern_with_star", ["*/", "!keep/"], [["a", true, true], ["a", false, false], ["a/f", false, true], ["keep", true, false], ["keep/f", false, false], ["x/keep", true, true]]], ["deep_reinclude", ["a/*", "!a/b/", "a/b/*", "!a/b/c"], [["a/x", false, true], ["a/b", true, false], ["a/b/c", false, false], ["a/b/d", false, true], ["a/b/c", true, false]]]]''')


class HeldOut(unittest.TestCase):
    pass


def _make(patterns, rows):
    def test(self):
        for path, is_dir, want in rows:
            with self.subTest(patterns=patterns, path=path, is_dir=is_dir):
                self.assertIs(ignored(list(patterns), path, is_dir), want)
    return test


for _family, _patterns, _rows in CASES:
    setattr(HeldOut, "test_" + _family, _make(_patterns, _rows))
