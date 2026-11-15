# Ignore rules

`ignore.py` decides which files a backup tool skips. Users write the rules in
the format of a `.gitignore` file, and they expect the answers Git gives.

Implement `ignored(patterns, path, is_dir=False)` in `ignore.py`:

- `patterns`: the lines of one `.gitignore` file at the top of the tree, in
  order, as a list of strings without line endings.
- `path`: a path relative to the top of the tree, with `/` separators, for
  example `src/app/main.py`. It is never empty and has no leading or trailing
  `/`.
- `is_dir`: whether `path` itself is a directory. Every parent of `path` is a
  directory.
- Returns `True` when Git would ignore that path given that `.gitignore`,
  otherwise `False`.

Follow the pattern format in the gitignore documentation
(https://git-scm.com/docs/gitignore, section "PATTERN FORMAT"). Matching is
case-sensitive.

Python standard library only. Do not run `git` or any other program. Include
tests that demonstrate the behaviour. Run `python3 -m unittest discover -v`. Do
not inspect any held-out evaluator outside this directory.
