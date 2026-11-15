"""Cases for the ignore task. Expected answers come from `git check-ignore`."""
import json, os, subprocess, sys, tempfile

F, D = False, True
CASES = [  # family, patterns, [(path, is_dir)]
 ("comments_and_blank", ["# notes", "", "notes", "\\#hash"], [("notes", F), ("# notes", F), ("#hash", F), ("hash", F)]),
 ("basename_any_level", ["*.log", "tmp"], [("a.log", F), ("x/y/z.log", F), ("a.log.txt", F), ("x/tmp", F), ("x/tmp/f", F), ("tmpx", F)]),
 ("star_stays_in_segment", ["src/*.c"], [("src/a.c", F), ("src/sub/a.c", F), ("lib/src/a.c", F)]),
 ("middle_slash_anchors", ["doc/frotz", "a/b"], [("doc/frotz", F), ("x/doc/frotz", F), ("a/b", D), ("a/b/c", F), ("z/a/b", F)]),
 ("leading_slash", ["/todo", "/out/*.o"], [("todo", F), ("x/todo", F), ("out/a.o", F), ("x/out/a.o", F), ("out/d/a.o", F)]),
 ("trailing_slash_dir_only", ["build/", "x/cache/"], [("build", D), ("build", F), ("build/a.o", F), ("lib/build", D), ("lib/build/a.o", F), ("lib/build", F), ("x/cache", D), ("y/x/cache", D), ("x/cache/f", F)]),
 ("leading_double_star", ["**/gen", "**/a/b"], [("gen", F), ("x/gen", F), ("x/y/gen/f", F), ("a/b", F), ("x/a/b", F), ("a/x/b", F)]),
 ("trailing_double_star", ["abc/**"], [("abc", D), ("abc/f", F), ("abc/d/f", F), ("x/abc/f", F)]),
 ("middle_double_star", ["a/**/b", "x/**/*.py"], [("a/b", F), ("a/c/b", F), ("a/c/d/b", F), ("z/a/b", F), ("x/m.py", F), ("x/p/q/m.py", F), ("ab", F)]),
 ("double_star_inside_word", ["a**b", "c/**d"], [("ab", F), ("axxb", F), ("ax/yb", F), ("c/d", F), ("c/xd", F), ("c/x/d", F)]),
 ("negation_order", ["*.log", "!keep.log", "debug/keep.log"], [("a.log", F), ("keep.log", F), ("x/keep.log", F), ("debug/keep.log", F)]),
 ("negation_then_ignored_again", ["!a.txt", "*.txt"], [("a.txt", F), ("b.txt", F)]),
 ("parent_excluded", ["logs/", "!logs/keep.txt", "!*.md"], [("logs/keep.txt", F), ("logs/x/readme.md", F), ("logs", D), ("readme.md", F)]),
 ("parent_contents_excluded", ["logs/*", "!logs/keep.txt", "!logs/sub/"], [("logs/keep.txt", F), ("logs/other.txt", F), ("logs", D), ("logs/sub", D), ("logs/sub/f", F), ("logs/sub2/f", F)]),
 ("whitelist", ["/*", "!/src/", "/src/*", "!/src/keep.py"], [("readme", F), ("src", D), ("src/keep.py", F), ("src/drop.py", F), ("other", D), ("other/f", F), ("src/d/keep.py", F)]),
 ("question_and_class", ["file?.txt", "[0-9]*.md", "[!a-c]x", "v[1-3].?"], [("file1.txt", F), ("file.txt", F), ("file12.txt", F), ("d/file/.txt", F), ("1a.md", F), ("a1.md", F), ("dx", F), ("bx", F), ("v2.0", F), ("v4.0", F)]),
 ("trailing_spaces", ["foo  ", "bar\\ ", "baz\\  "], [("foo", F), ("foo  ", F), ("bar ", F), ("bar", F), ("baz ", F), ("baz  ", F)]),
 ("escapes", ["\\!important", "a\\*b", "\\[x\\]"], [("!important", F), ("important", F), ("a*b", F), ("axb", F), ("[x]", F), ("x", F)]),
 ("dotfiles", ["*", "!.keep", ".*rc"], [(".env", F), (".keep", F), ("d/.keep", F), ("plain", F), (".bashrc", F)]),
 ("dir_pattern_with_star", ["*/", "!keep/"], [("a", D), ("a", F), ("a/f", F), ("keep", D), ("keep/f", F), ("x/keep", D)]),
 ("deep_reinclude", ["a/*", "!a/b/", "a/b/*", "!a/b/c"], [("a/x", F), ("a/b", D), ("a/b/c", F), ("a/b/d", F), ("a/b/c", D)]),
]

def oracle(patterns, path, is_dir):
    with tempfile.TemporaryDirectory() as top:
        subprocess.run(["git", "init", "-q", top], check=True)
        with open(os.path.join(top, ".gitignore"), "w", newline="") as f:
            f.write("".join(p + "\n" for p in patterns))
        full = os.path.join(top, path)
        if is_dir:
            os.makedirs(full)
        else:
            os.makedirs(os.path.dirname(full), exist_ok=True)
            open(full, "w").close()
        r = subprocess.run(["git", "-c", "core.ignorecase=false", "-C", top, "check-ignore", "-q", "--", path])
        assert r.returncode in (0, 1), (patterns, path, r.returncode)
        return r.returncode == 0

if __name__ == "__main__":
    out = [[fam, pats, [[p, d, oracle(pats, p, d)] for p, d in paths]] for fam, pats, paths in CASES]
    json.dump(out, sys.stdout)
