"""Gitignore-style pattern matching for a backup tool.

Implements the "PATTERN FORMAT" section of the gitignore documentation
(https://git-scm.com/docs/gitignore) for a single .gitignore file placed at
the top of the tree. Matching is case-sensitive.

Rules implemented:

- Blank lines and lines starting with ``#`` are ignored; ``\\#`` and ``\\!``
  escape a leading hash or bang.
- Trailing spaces are ignored unless escaped with a backslash.
- A ``!`` prefix negates the pattern; the last matching pattern decides.
  A path under an already-excluded directory cannot be re-included.
- A trailing ``/`` makes the pattern match directories only.
- A pattern containing a ``/`` (other than a trailing one) is anchored to
  the top of the tree; otherwise it matches the basename at any level.
- ``**`` semantics: leading ``**/`` and middle ``/**/`` match zero or more
  directories; trailing ``/**`` matches everything inside. Any other run of
  consecutive asterisks behaves like a single ``*``.
- ``*`` matches anything except ``/``; ``?`` matches one character except
  ``/``; ``[...]`` matches one character from the class (``[!...]`` or
  ``[^...]`` negates, POSIX classes such as ``[[:alpha:]]`` are supported).
"""

import re

# One rule compiled from one line of the .gitignore file.
_ZERO_OR_MORE_DIRS = object()


_POSIX_CLASSES = {
    "alpha": "a-zA-Z",
    "digit": "0-9",
    "alnum": "a-zA-Z0-9",
    "upper": "A-Z",
    "lower": "a-z",
    "space": r" \t\r\n\v\f",
    "blank": r" \t",
    "punct": re.escape("!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~"),
    "xdigit": "0-9A-Fa-f",
    "cntrl": r"\x00-\x1f\x7f",
    "graph": r"\x21-\x7e",
    "print": r"\x20-\x7e",
    "word": "a-zA-Z0-9_",
}


def _rstrip_unescaped_spaces(line):
    """Drop trailing spaces unless they are escaped with a backslash."""
    end = len(line)
    while end > 0 and line[end - 1] == " ":
        j = end - 2
        backslashes = 0
        while j >= 0 and line[j] == "\\":
            backslashes += 1
            j -= 1
        if backslashes % 2:
            break
        end -= 1
    return line[:end]


def _parse_char_class(text, start):
    """Translate ``[...]`` starting at ``text[start] == '['``.

    Returns ``(regex_fragment, next_index)``, or ``None`` when the class is
    unterminated (the ``[`` is then treated as a literal character).
    """
    i = start + 1
    parts = ["["]
    if i < len(text) and text[i] in "!^":
        parts.append("^")
        i += 1
    first = True
    while i < len(text):
        c = text[i]
        if c == "]" and not first:
            parts.append("]")
            return "".join(parts), i + 1
        first = False
        if c == "[" and text.startswith("[:", i):
            end = text.find(":]", i + 2)
            if end != -1 and text[i + 2 : end] in _POSIX_CLASSES:
                parts.append(_POSIX_CLASSES[text[i + 2 : end]])
                i = end + 2
                continue
            parts.append(r"\[")
            i += 1
        elif c == "\\" and i + 1 < len(text):
            parts.append(re.escape(text[i + 1]))
            i += 2
        elif c in "]\\^[":
            parts.append("\\" + c)
            i += 1
        else:
            parts.append(c)
            i += 1
    return None


def _segment_regex(segment):
    """Translate one pattern segment (containing no ``/``) to regex text.

    ``*`` matches anything except ``/`` (a run of consecutive asterisks
    counts as one), ``?`` matches one character except ``/``, backslash
    escapes the next character, and ``[...]`` is a character class.
    """
    out = []
    i = 0
    n = len(segment)
    while i < n:
        c = segment[i]
        if c == "\\" and i + 1 < n:
            out.append(re.escape(segment[i + 1]))
            i += 2
        elif c == "*":
            while i < n and segment[i] == "*":
                i += 1
            out.append("[^/]*")
        elif c == "?":
            out.append("[^/]")
            i += 1
        elif c == "[":
            parsed = _parse_char_class(segment, i)
            if parsed is None:
                out.append(re.escape("["))
                i += 1
            else:
                out.append(parsed[0])
                i = parsed[1]
        else:
            out.append(re.escape(c))
            i += 1
    return "".join(out)


class _Rule:
    """One compiled .gitignore pattern line."""

    __slots__ = ("negated", "dir_only", "anchored", "regex")

    def __init__(self, negated, dir_only, anchored, regex):
        self.negated = negated
        self.dir_only = dir_only
        self.anchored = anchored
        self.regex = regex

    def matches(self, path, is_dir):
        if self.dir_only and not is_dir:
            return False
        target = path if self.anchored else path.rsplit("/", 1)[-1]
        return self.regex.match(target) is not None


def _compile_line(line):
    """Compile one .gitignore line into a _Rule, or None to skip it."""
    line = _rstrip_unescaped_spaces(line)
    if not line or line.startswith("#"):
        return None

    negated = line.startswith("!")
    if negated:
        line = line[1:]

    dir_only = False
    while line.endswith("/"):
        j = len(line) - 2
        backslashes = 0
        while j >= 0 and line[j] == "\\":
            backslashes += 1
            j -= 1
        if backslashes % 2:
            break
        dir_only = True
        line = line[:-1]

    if not line:
        return None

    anchored = "/" in line
    if line.startswith("/"):
        line = line[1:]

    # ``**`` special cases involving slashes. Any remaining run of ``*``
    # inside a segment is handled by _segment_regex as a regular asterisk.
    leading_any = line.startswith("**/")
    if leading_any:
        line = line[3:]
    trailing_all = line.endswith("/**") and len(line) >= 3
    if trailing_all:
        line = line[:-3]

    segments = line.split("/")
    pieces = []
    last = len(segments) - 1
    for idx, segment in enumerate(segments):
        if segment == "**" and 0 < idx < last:
            # ``/**/`` in the middle: zero or more directories.
            pieces.append("(?:[^/]+/)*")
        else:
            pieces.append(_segment_regex(segment) + "/")
    body = "".join(pieces)
    if body.endswith("/"):
        body = body[:-1]
    if leading_any:
        body = "(?:[^/]+/)*" + body
    if trailing_all:
        body += "(?:/.+)?"

    regex = re.compile(r"\A(?:%s)\Z" % body) if body else None
    if regex is None:
        return None
    return _Rule(negated, dir_only, anchored, regex)


_rule_cache = {}


def _compiled_rules(patterns):
    key = tuple(patterns)
    rules = _rule_cache.get(key)
    if rules is None:
        rules = []
        for line in key:
            rule = _compile_line(line)
            if rule is not None:
                rules.append(rule)
        _rule_cache[key] = rules
    return rules


def _decide(rules, path, is_dir):
    """Last matching rule decides; no match means not ignored."""
    result = False
    for rule in rules:
        if rule.matches(path, is_dir):
            result = not rule.negated
    return result


def ignored(patterns, path, is_dir=False):
    """Return True when Git would ignore ``path`` given these .gitignore rules.

    ``patterns`` are the lines of one .gitignore file at the top of the tree,
    in order, without line endings. ``path`` is a ``/``-separated path
    relative to the top of the tree. ``is_dir`` says whether ``path`` itself
    is a directory (every parent of ``path`` is always a directory).
    """
    rules = _compiled_rules(patterns)
    parts = path.split("/")
    # An excluded parent directory cannot be re-included below, so a match
    # on any ancestor directory makes the whole subtree ignored.
    for i in range(1, len(parts)):
        if _decide(rules, "/".join(parts[:i]), True):
            return True
    return _decide(rules, path, is_dir)
