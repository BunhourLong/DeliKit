"""Decide which paths a backup tool skips, using .gitignore-style rules.

Implements `ignored(patterns, path, is_dir=False)` following the pattern
format documented at https://git-scm.com/docs/gitignore ("PATTERN FORMAT"),
matching the answers Git gives:

- blank lines and `#` comments never match anything;
- a leading `!` negates a pattern, and the last matching pattern decides,
  except that nothing can be re-included while a parent directory of the
  path is excluded;
- a trailing `/` makes a pattern match directories only;
- a `/` at the beginning or middle anchors the pattern at the top of the
  tree, otherwise the pattern matches at any level;
- `*` and `?` never match `/`, `[...]` classes never match `/` either;
- `**` matches across directories only in the documented positions
  (leading `**/`, trailing `/**`, and `/**/` in the middle); other
  consecutive asterisks behave like a single `*`;
- a backslash escapes the next character, and a backslash at the very end
  of a pattern is invalid and never matches;
- matching is case-sensitive.
"""

import re

_NEVER_MATCH = re.compile(r"(?!)")

# POSIX classes git supports inside character ranges (fnmatch-style).
_POSIX_CLASSES = {
    "alnum": "0-9A-Za-z",
    "alpha": "A-Za-z",
    "blank": r" \t",
    "cntrl": r"\x00-\x1f\x7f",
    "digit": "0-9",
    "graph": r"\x21-\x7e",
    "lower": "a-z",
    "print": r"\x20-\x7e",
    "punct": r"!-/:-@\[-`{-~",
    "space": r" \t\n\r\f\v",
    "upper": "A-Z",
    "xdigit": "0-9A-Fa-f",
}


class _Rule:
    """One compiled .gitignore line."""

    __slots__ = ("regex", "negate", "dir_only")

    def __init__(self, regex, negate, dir_only):
        self.regex = regex
        self.negate = negate
        self.dir_only = dir_only


def ignored(patterns, path, is_dir=False):
    """Return True when Git would ignore `path` given the `.gitignore` lines."""
    rules = [_compile(line) for line in patterns]
    parts = path.split("/")
    # Walk the ancestors (always directories); once one is excluded, Git
    # never descends, so nothing underneath can be re-included.
    excluded = False
    for index in range(1, len(parts)):
        if excluded:
            break
        if _decides(rules, "/".join(parts[:index]), True) is True:
            excluded = True
    if excluded:
        return True
    return _decides(rules, path, bool(is_dir)) is True


def _decides(rules, path, is_dir):
    """The last matching pattern decides: True=ignore, False=re-include, None=no match."""
    verdict = None
    for rule in rules:
        if rule is None:
            continue
        if rule.dir_only and not is_dir:
            continue
        if rule.regex.fullmatch(path):
            verdict = not rule.negate
    return verdict


def _compile(line):
    """Compile one .gitignore line into a _Rule, or None if it matches nothing."""
    pattern = _strip_trailing_spaces(line)
    if pattern == "" or pattern.startswith("#"):
        return None
    negate = pattern.startswith("!")
    if negate:
        pattern = pattern[1:]
        if pattern == "":
            return None
    dir_only = pattern.endswith("/")
    if dir_only:
        pattern = pattern[:-1]
        if pattern == "":
            return None
    # A separator at the beginning or middle anchors the pattern at the
    # top of the tree; a trailing separator only marks a directory pattern.
    anchored = "/" in pattern
    if pattern.startswith("/"):
        pattern = pattern[1:]
    if not anchored:
        pattern = "**/" + pattern
    regex = _translate(pattern)
    if regex is None:
        # Invalid pattern (trailing backslash, unterminated class): Git
        # says it never matches anything.
        return _Rule(_NEVER_MATCH, negate, dir_only)
    return _Rule(re.compile(regex), negate, dir_only)


def _strip_trailing_spaces(line):
    """Drop trailing spaces unless they are quoted with a backslash."""
    end = len(line)
    while end > 0 and line[end - 1] == " ":
        backslashes = 0
        k = end - 1
        while k > 0 and line[k - 1] == "\\":
            backslashes += 1
            k -= 1
        if backslashes % 2 == 1:
            break
        end -= 1
    return line[:end]


def _translate(pattern):
    """Translate a .gitignore pattern to an anchored regex, or None if invalid.

    Follows Git's wildmatch with WM_PATHNAME: `*` and `?` never match `/`,
    character classes never match `/`, and `**` only spans directories in
    the documented positions.
    """
    out = []
    i = 0
    n = len(pattern)
    while i < n:
        char = pattern[i]
        if char == "\\":
            if i + 1 >= n:
                return None  # a trailing backslash is an invalid pattern
            out.append(re.escape(pattern[i + 1]))
            i += 2
        elif char == "*":
            j = i
            while j < n and pattern[j] == "*":
                j += 1
            prev = pattern[i - 1] if i > 0 else ""
            after = pattern[j] if j < n else ""
            if j - i == 2 and (i == 0 or prev == "/") and (after == "/" or after == ""):
                if after == "/":
                    out.append("(?:[^/]+/)*")  # **/ matches zero or more directories
                    i = j + 1
                else:
                    out.append(".*")  # trailing /** matches everything inside
                    i = j
            else:
                out.append("[^/]*")  # other consecutive asterisks are regular
                i = j
        elif char == "?":
            out.append("[^/]")
            i += 1
        elif char == "[":
            fragment = _char_class(pattern, i)
            if fragment is None:
                return None
            fragment, i = fragment
            out.append(fragment)
        else:
            out.append(re.escape(char))
            i += 1
    return "".join(out)


def _char_class(pattern, start):
    """Translate `[...]` starting at `start`; returns (fragment, next index) or None."""
    i = start + 1
    n = len(pattern)
    negate = False
    if i < n and pattern[i] in "!^":
        negate = True
        i += 1
    alts = []
    first = True
    while i < n:
        if pattern[i] == "]" and not first:
            break
        first = False
        if pattern[i] == "[" and i + 1 < n and pattern[i + 1] == ":":
            end = pattern.find(":]", i + 2)
            if end != -1:
                name = pattern[i + 2 : end]
                if name not in _POSIX_CLASSES:
                    return None  # malformed [:class:] never matches
                alts.append(_POSIX_CLASSES[name])
                i = end + 2
                continue
        if pattern[i] == "\\" and i + 1 < n:
            char = pattern[i + 1]
            i += 2
        else:
            char = pattern[i]
            i += 1
        if char != "/":
            if i < n and pattern[i] == "-" and i + 1 < n and pattern[i + 1] != "]":
                i += 1
                if pattern[i] == "\\" and i + 1 < n:
                    high = pattern[i + 1]
                    i += 2
                else:
                    high = pattern[i]
                    i += 1
                alts.append(_class_range(char, high))
            else:
                alts.append(_class_char(char))
    if i >= n:
        return None  # unterminated class never matches
    if not alts:
        return _NEVER_MATCH.pattern, i + 1  # a class of only "/" matches nothing
    if negate:
        return "[^/%s]" % "".join(alts), i + 1
    return "[%s]" % "".join(alts), i + 1


def _class_char(char):
    """Escape one character for use inside a regex character class."""
    if char in "\\]^-":
        return "\\" + char
    return char


def _class_range(low, high):
    """One character range for a class; `/` inside a range is excluded."""
    low_ord, high_ord = ord(low), ord(high)
    if low_ord <= 0x2F <= high_ord:  # '/' can never be matched by a class
        parts = []
        if low_ord < 0x2F:
            parts.append("%s-\\x2e" % _class_char(low))
        if high_ord > 0x2F:
            parts.append("\\x30-%s" % _class_char(high))
        return "".join(parts)
    return "%s-%s" % (_class_char(low), _class_char(high))
