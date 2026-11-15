"""Gitignore-style ignore rules for the backup tool.

Implements `ignored`, which decides whether Git would ignore a path given
the lines of one `.gitignore` file at the top of the tree.  The pattern
format follows https://git-scm.com/docs/gitignore (section "PATTERN
FORMAT").
"""

import re

__all__ = ["ignored"]


def ignored(patterns, path, is_dir=False):
    """Return True when Git would ignore `path` given `.gitignore` `patterns`.

    `patterns` are the lines of one `.gitignore` file at the top of the
    tree, in order, without line endings.  `path` is relative to the top
    of the tree with `/` separators, never empty, with no leading or
    trailing `/`.  `is_dir` says whether `path` itself is a directory;
    every parent of `path` is a directory.
    """
    rules = [_Rule(line) for line in patterns]
    parts = path.split("/")
    # Walk down the path one component at a time, the way Git does: when
    # the last pattern matching a directory ignores it, the directory is
    # excluded and nothing inside it can be re-included.
    for depth in range(1, len(parts) + 1):
        candidate = "/".join(parts[:depth])
        candidate_is_dir = depth < len(parts) or is_dir
        verdict = None  # None: no match; True: ignored; False: re-included
        for rule in rules:
            if rule.dir_only and not candidate_is_dir:
                continue
            if rule.matches(candidate):
                verdict = not rule.negate
        if verdict:
            return True
    return False


def _strip_trailing_spaces(line):
    """Drop trailing spaces unless each is escaped with a backslash."""
    while line.endswith(" "):
        # Count the backslashes directly before the final space; an odd
        # number means the space itself is escaped and must be kept.
        backslashes = 0
        i = len(line) - 2
        while i >= 0 and line[i] == "\\":
            backslashes += 1
            i -= 1
        if backslashes % 2 == 1:
            break
        line = line[:-1]
    return line


class _Rule:
    """One non-empty, non-comment line of a .gitignore file."""

    __slots__ = ("negate", "dir_only", "anchored", "regex")

    def __init__(self, line):
        self.negate = False
        self.dir_only = False
        self.anchored = False
        self.regex = None
        self._parse(line)

    def _parse(self, line):
        if not line or line.startswith("#"):
            return  # blank line or comment never matches
        if line.startswith("!"):
            self.negate = True
            line = line[1:]
        line = _strip_trailing_spaces(line)
        if not line:
            return
        # An unescaped trailing slash restricts the pattern to directories.
        while line.endswith("/"):
            self.dir_only = True
            line = line[:-1]
        if not line:
            return
        # A separator anywhere else anchors the pattern to the top of the
        # tree; without one, the pattern matches at any depth.
        if "/" in line:
            self.anchored = True
            if line.startswith("/"):
                line = line[1:]
        self.regex = re.compile(_build_regex(line), re.DOTALL)

    def matches(self, candidate):
        """Whether this rule matches `candidate` (a path below the top)."""
        if self.regex is None:
            return False
        target = candidate if self.anchored else candidate.rpartition("/")[2]
        return self.regex.fullmatch(target) is not None


def _build_regex(body):
    """Translate a gitignore pattern body into a regex source string."""
    parts = []
    if body.startswith("**/"):
        # A leading "**/" matches in all directories, including the top.
        parts.append("(?:[^/]+/)*")
        body = body[3:]
    i = 0
    n = len(body)
    while i < n:
        c = body[i]
        if c == "\\":
            if i + 1 < n:
                parts.append(re.escape(body[i + 1]))
                i += 2
            else:
                parts.append(re.escape("\\"))
                i += 1
        elif c == "*":
            j = i
            while j < n and body[j] == "*":
                j += 1
            if j - i >= 2 and parts and parts[-1] == "/":
                if j == n:
                    # A trailing "/**" matches everything inside.
                    parts.append(".+")
                elif body[j] == "/":
                    # "/**/" matches zero or more directories.
                    parts.append("(?:[^/]+/)*")
                    j += 1
                else:
                    parts.append("[^/]*")
            else:
                parts.append("[^/]*")
            i = j
        elif c == "?":
            parts.append("[^/]")
            i += 1
        elif c == "[":
            end = _class_end(body, i)
            if end is None:
                parts.append(re.escape("["))
                i += 1
            else:
                parts.append(_class_regex(body, i, end))
                i = end + 1
        else:
            parts.append(re.escape(c))
            i += 1
    return "".join(parts)


def _class_end(body, start):
    """Index of the `]` closing the class at `start`, or None."""
    i = start + 1
    n = len(body)
    if i < n and body[i] in "!^":
        i += 1
    if i < n and body[i] == "]":
        i += 1
    while i < n:
        if body[i] == "\\":
            i += 2
            continue
        if body[i] == "]":
            return i
        i += 1
    return None


def _class_regex(body, start, end):
    """Regex source for the character class body[start:end+1]."""
    content = body[start + 1:end]
    negate = content[:1] in ("!", "^")
    if negate:
        content = content[1:]
    out = []
    i = 0
    while i < len(content):
        if content[i] == "\\" and i + 1 < len(content):
            out.append(_class_char(content[i + 1]))
            i += 2
        else:
            out.append(_class_char(content[i]))
            i += 1
    if not out:
        return re.escape("[")
    return "[" + ("^" if negate else "") + "".join(out) + "]"


def _class_char(c):
    if c in "\\]^":
        return "\\" + c
    return c  # "-" is left alone so ranges like [a-z] survive
