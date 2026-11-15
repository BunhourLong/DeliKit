"""Tests for ignore.ignored() — gitignore PATTERN FORMAT behaviour.

Every case from the task's merged case list is represented, plus additional
derived cases (marked "derived" in comments).  The expectations follow the
PATTERN FORMAT section of https://git-scm.com/docs/gitignore.
"""

import unittest

from ignore import ignored


# (patterns, path, is_dir, expected)
CASES = [
    # --- Decision procedure / ancestor semantics (R5) ---
    (["build/"], "build/x.js", False, True),
    (["build/"], "a/build/x.js", False, True),
    (["/build/"], "a/build/x.js", False, False),
    (["build"], "build/x.js", False, True),
    (["doc/frotz"], "doc/frotz/x", False, True),
    (["foo"], "a/foo/b", False, True),
    (["*.log"], "a.log/x", False, True),
    (["*/*"], "a/b/c", False, True),
    (["**/b"], "a/b/c", False, True),
    (["foo/*"], "foo/bar/hello.c", False, True),
    (["foo/bar"], "x/foo/bar", False, False),
    (["a/*.log"], "a/x/b.log", False, False),  # fnmatch's * crosses '/'
    # --- Directories only / is_dir (R7) ---
    (["foo/"], "foo", False, False),
    (["foo/"], "foo", True, True),
    (["foo/"], "foo/x", False, True),
    (["foo/bar/"], "foo/bar", False, False),
    (["foo/bar/"], "foo/bar", True, True),
    (["*.log"], "x.log", True, True),
    (["foo/**/"], "foo/x", False, False),
    (["foo/**/"], "foo/x", True, True),
    (["foo", "!foo/"], "foo", False, True),
    (["/"], "x", True, False),
    # --- Negation / last matching pattern wins (R4, R5) ---
    (["!a.log", "*.log"], "a.log", False, True),
    (["*.log", "!keep.log"], "sub/keep.log", False, False),
    (["*.log", "!keep.log"], "keep.log/x", False, False),
    (["build/", "!build/x.js"], "build/x.js", False, True),
    (["build/", "!build/"], "build/x.js", False, False),
    (["build/", "!build/", "build/x.js"], "build/x.js", False, True),
    (["foo", "!foo/"], "foo/f", False, False),
    (["foo/", "!foo"], "foo", True, False),
    (["!foo", "foo/"], "foo", True, True),
    (["foo/", "!foo/"], "foo/x", False, False),
    (["foo/*", "!foo/bar"], "foo/bar/x", False, False),
    (["foo/*", "!foo/bar"], "foo/baz/x", False, True),
    (["/*", "!/foo", "/foo/*", "!/foo/bar"], "foo/bar/x", False, False),
    (["/*", "!/foo", "/foo/*", "!/foo/bar"], "foo/baz/x", False, True),
    (["/*", "!/foo", "/foo/*", "!/foo/bar"], "foo", True, False),
    (["/*", "!/foo", "/foo/*", "!/foo/bar"], "other", False, True),
    (["foo/**", "!foo/bar"], "foo/bar/baz", False, True),
    (["*", "!*/"], "a/b", False, True),
    (["*", "!*/", "!*.md"], "a/README.md", False, False),
    (["*", "!*/", "!*.md"], "a/x.js", False, True),
    # --- Anchoring (R6) ---
    (["hello.*"], "a/hello.java", False, True),
    (["/hello.*"], "a/hello.java", False, False),
    (["doc/frotz"], "a/doc/frotz", True, False),
    (["frotz/"], "a/frotz", True, True),
    (["/b"], "a/b/c", False, False),
    (["b"], "a/b/c", False, True),
    (["/*"], "a/b", False, True),
    (["/*", "!/a"], "a/b", False, False),
    (["*", "!a"], "a/b", False, True),
    (["a*b"], "a/b", False, False),
    (["foo**/bar"], "foo/bar", False, True),
    (["foo**/bar"], "foobar", False, False),
    # --- Globs (R8) ---
    (["*"], "a/b", False, True),
    (["a?b"], "a/b", False, False),
    (["[abc].txt"], "b.txt", False, True),
    (["[!abc].txt"], "b.txt", False, False),
    (["[!abc].txt"], "d.txt", False, True),
    (["[a-c].txt"], "b.txt", False, True),
    (["[^a].txt"], "b.txt", False, True),
    (["a[/]b"], "a/b", False, False),
    (["*"], ".hidden", False, True),  # no dotfile special case
    # --- Globstar (R9) ---
    (["**/foo"], "foo", False, True),
    (["**/foo"], "a/b/foo", False, True),
    (["**/foo/bar"], "foo/bar", False, True),
    (["**/foo/bar"], "x/y/foo/bar", False, True),
    (["**/foo/bar"], "foo/x/bar", False, False),
    (["a/**/b"], "a/b", False, True),
    (["a/**/b"], "a/x/y/b", False, True),
    (["a/**/b"], "a/xb", False, False),
    (["abc/**"], "abc", True, False),
    (["abc/**"], "abc/x", False, True),
    (["abc/**"], "abc/x/y", False, True),
    (["**"], "a/b", False, True),
    (["**/"], "a", False, False),
    (["**/"], "a", True, True),
    (["**/"], "a/b", False, True),
    (["a**b"], "axxb", False, True),
    (["a**b"], "a/b", False, False),
    (["a/**b"], "a/xb", False, True),
    (["a/**b"], "a/x/yb", False, False),
    # --- Lines, comments, escapes (R2, R3, R10) ---
    (["#x"], "#x", False, False),
    (["\\#x"], "#x", False, True),
    (["!x"], "!x", False, False),
    (["\\!x"], "!x", False, True),
    (["a!b"], "a!b", False, True),
    (["foo "], "foo", False, True),
    (["foo "], "foo ", False, False),
    (["foo\\ "], "foo ", False, True),
    (["foo\\ "], "foo", False, False),
    ([" foo"], " foo", False, True),
    ([" foo"], "foo", False, False),
    (["   "], "x", False, False),
    (["a\\*b"], "a*b", False, True),
    (["a\\*b"], "axxb", False, False),
    (["a\\b"], "ab", False, True),
    (["foo\\"], "foo", False, False),  # lone trailing backslash: invalid
    (["a#b"], "a#b", False, True),
    ([""], "x", False, False),
    # --- Case sensitivity and edges (R1, R2, R10) ---
    (["*.LOG"], "a.log", False, False),
    (["README"], "readme", False, False),
    ([], "x", False, False),
    (["#c", ""], "x", False, False),
    # --- Derived extras ---
    (["a?c"], "abc", False, True),            # '?' matches exactly one char
    (["a?c"], "ac", False, False),            # ...and needs one
    (["[a-c].txt"], "d.txt", False, False),   # range has an upper end
    (["[!a]/b"], "x/b", False, True),         # class can't match '/'
    (["\\\\"], "x", False, False),            # lone backslash pattern
    (["!"], "!", False, False),               # '!' alone matches nothing
    (["/foo"], "foo", True, True),            # anchored exact dir name
    (["/foo"], "foo/x", False, True),         # via ancestor exclusion
    (["build/"], "build", True, True),        # dir-only vs dir path
    (["foo/"], "foo/bar/x", False, True),     # deep under excluded dir
    (["**/"], "a/b/c", True, True),           # every dir, any depth
    (["**/foo"], "a/foo/x", False, True),     # foo/ itself matched as dir
    (["a/", "!a/b/", "a/b/c"], "a/b/c", False, True),  # no re-include past
                                                       # an excluded parent
    (["a", "!a", "a/b"], "a/b", False, True),
    (["!foo/"], "foo", False, False),         # dir-only negation vs file
    (["foo/ "], "foo", True, True),           # trailing spaces then slash
    (["#c  "], "x", False, False),            # comment with trailing spaces
    (["ab["], "ab[", False, False),           # unterminated '[' never matches
    (["[a-]x"], "ax", False, True),           # '-' at end is literal
    (["[-a]x"], "-x", False, True),           # '-' at start is literal
    (["[]]x"], "]x", False, True),            # ']' first in class is literal
    (["[z-a]x"], "bx", False, False),         # reversed range never matches
    (["foo/**"], "foo", True, False),         # /** never matches dir itself
    (["abc/**"], "abc/x", True, True),        # works with is_dir=True
    (["*.log", "*.LOG"], "a.log", False, True),   # last matching wins
    (["*.LOG", "*.log"], "A.LOG", False, True),   # ...even case-flipped
]


class CaseListTests(unittest.TestCase):
    def test_cases(self):
        for patterns, path, is_dir, expected in CASES:
            with self.subTest(patterns=patterns, path=path, is_dir=is_dir):
                self.assertEqual(ignored(patterns, path, is_dir), expected)


class PublicBehaviourTests(unittest.TestCase):
    """The behaviours test_public.py pins down, repeated for readability."""

    def test_extension_pattern(self):
        self.assertTrue(ignored(["*.log"], "server.log"))
        self.assertFalse(ignored(["*.log"], "server.txt"))

    def test_comment_and_blank_lines(self):
        self.assertFalse(ignored(["# build output", ""], "build"))

    def test_negation(self):
        self.assertFalse(ignored(["*.log", "!keep.log"], "keep.log"))

    def test_default_is_file(self):
        # Without is_dir the path counts as a file, so a dirs-only
        # pattern ("foo/") does not match it.
        self.assertFalse(ignored(["foo/"], "foo"))
        self.assertTrue(ignored(["foo/"], "foo", True))


if __name__ == "__main__":
    unittest.main()


class RegressionTests(unittest.TestCase):
    """Regressions for D1–D4 found by the independent reviewer."""

    # --- D1: trailing-space trimming (git trim_trailing_spaces) ---
    def test_d1_space_run_fully_trimmed(self):
        self.assertTrue(ignored(["foo  "], "foo"))

    def test_d1_trim_consumes_path_space(self):
        self.assertFalse(ignored(["foo  "], "foo ", False))

    def test_d1_whitespace_only_line_is_blank(self):
        self.assertFalse(ignored(["  "], " "))

    def test_d1_glob_with_space_run(self):
        self.assertFalse(ignored(["*.log  "], "x.log "))

    def test_d1_single_space_behaviour_kept(self):
        self.assertTrue(ignored(["foo "], "foo"))
        self.assertFalse(ignored(["foo "], "foo "))
        self.assertTrue(ignored(["foo\\ "], "foo "))
        self.assertFalse(ignored(["foo\\ "], "foo"))

    # --- D2: any backslash resets the trim candidate ---
    def test_d2_escape_clears_candidate(self):
        self.assertTrue(ignored(["a \\x"], "a x"))
        self.assertFalse(ignored(["a \\x"], "a"))
        self.assertTrue(ignored([" \\x"], " x"))

    def test_d2_pinned(self):
        self.assertTrue(ignored(["a b\\ "], "a b "))
        self.assertFalse(ignored(["foo\\"], "foo"))

    # --- D3: escaped slash anchors and matches a literal '/' ---
    def test_d3_escaped_slash_anchors(self):
        self.assertTrue(ignored(["a\\/b"], "a/b"))
        self.assertFalse(ignored(["a\\/b"], "x/a/b"))

    def test_d3_escaped_slash_dir_only(self):
        self.assertTrue(ignored(["a\\/b/"], "a/b", True))
        self.assertFalse(ignored(["a\\/b/"], "a/b", False))

    def test_d3_escaped_slash_with_globstar(self):
        self.assertTrue(ignored(["a/**\\/b"], "a/x/y/b"))

    # --- D4: POSIX named character classes ---
    def test_d4_posix_alpha(self):
        self.assertTrue(ignored(["[[:alpha:]]"], "a"))
        self.assertTrue(ignored(["[[:alpha:]0-9]"], "7"))
        self.assertFalse(ignored(["[[:digit:]]"], "a"))

    def test_d4_posix_more_classes(self):
        self.assertTrue(ignored(["[[:upper:]]"], "A"))
        self.assertFalse(ignored(["[[:upper:]]"], "a"))
        self.assertTrue(ignored(["[[:lower:]]"], "b"))
        self.assertTrue(ignored(["[[:alnum:]]"], "5"))
        self.assertTrue(ignored(["[[:space:]]"], " "))
        self.assertTrue(ignored(["[[:punct:]]"], "!"))
        self.assertTrue(ignored(["[[:xdigit:]]"], "f"))
        self.assertFalse(ignored(["[[:xdigit:]]"], "g"))
        self.assertFalse(ignored(["[[:space:]]"], "/"))

