"""Gitignore-style pattern matching.

Implements ``ignored(patterns, path, is_dir=False)`` following the PATTERN
FORMAT section of https://git-scm.com/docs/gitignore, including git's rule
that it is not possible to re-include a file if a parent directory of that
file is excluded.  Matching is case-sensitive.
"""

import re


class _Rule:
    """One compiled .gitignore pattern line."""

    __slots__ = ("negated", "dir_only", "anchored", "regex")

    def __init__(self, negated, dir_only, anchored, regex_source):
        self.negated = negated          # leading '!'
        self.dir_only = dir_only        # trailing '/'
        self.anchored = anchored        # pattern contains a '/', so it is
                                        # matched against the whole path
                                        # instead of the basename only
        self.regex = re.compile(regex_source, re.ASCII)

    def matches(self, path, is_dir):
        """Does this rule match ``path`` (a '/'-separated relative path)?"""
        if self.dir_only and not is_dir:
            return False
        # Patterns without a '/' match the basename at any depth; anchored
        # patterns are matched against the full path from the top of the tree.
        text = path if self.anchored else path.rpartition("/")[2]
        return self.regex.fullmatch(text) is not None


def ignored(patterns, path, is_dir=False):
    """Return True exactly when git would ignore ``path``.

    ``patterns`` are the lines of one .gitignore at the top of the tree, in
    order, without line endings.  ``path`` is relative to the top, uses '/'
    separators, and is never empty.  ``is_dir`` says whether ``path`` itself
    is a directory (all of its parents are directories).
    """
    rules = [rule for rule in map(_parse_line, patterns) if rule is not None]

    # Git does not descend into an excluded directory, so nothing under an
    # excluded ancestor can be re-included.  Walk the ancestors shallow -> 
    # deep; at each level the LAST matching pattern decides.
    parts = path.split("/")
    for depth in range(1, len(parts)):
        ancestor = "/".join(parts[:depth])
        rule = _last_matching(rules, ancestor, True)
        if rule is not None and not rule.negated:
            return True  # an ancestor directory is excluded

    # No ancestor is excluded (or an exclusion was cancelled by a matching
    # negation at that level): judge the path itself.
    rule = _last_matching(rules, path, bool(is_dir))
    return rule is not None and not rule.negated


def _last_matching(rules, path, is_dir):
    """The last rule (in order) matching ``path``, or None."""
    last = None
    for rule in rules:
        if rule.matches(path, is_dir):
            last = rule
    return last


def _parse_line(line):
    """Compile one .gitignore line; None if the line can never match."""
    if not line or line[0] == "#":
        return None  # blank line or comment
    line = _trim_trailing_spaces(line)
    if not line:
        return None
    # Each token is (character, escaped).  A trailing lone backslash makes
    # the pattern invalid, so it never matches.
    tokens = _tokenize(line)
    if tokens is None:
        return None

    negated = False
    if tokens[0] == ("!", False):
        negated = True
        tokens = tokens[1:]

    dir_only = False
    if tokens and tokens[-1] == ("/", False):
        dir_only = True
        tokens = tokens[:-1]

    if not tokens:
        return None  # '!', or '/' alone after stripping

    # Any '/' anchors the pattern to the top of the tree — git scans the
    # raw pattern (after removing the one trailing unescaped '/') for any
    # '/' character, so an ESCAPED slash ('\/') also anchors it.  A leading
    # *unescaped* '/' is just the anchor itself.
    anchored = any(ch == "/" for ch, _esc in tokens)
    if anchored and tokens[0] == ("/", False):
        tokens = tokens[1:]
        if not tokens:
            return None  # '/' alone

    regex_source = _build_regex(tokens)
    if regex_source is None:  # unterminated '[': pattern never matches
        return None
    return _Rule(negated, dir_only, anchored, regex_source)


def _trim_trailing_spaces(line):
    """Strip trailing spaces that are not escaped with a backslash.

    Mirrors git's trim_trailing_spaces(): scanning left to right, a
    backslash skips (protects) the following character; a lone trailing
    backslash leaves the line untouched.
    """
    # Mirrors git's trim_trailing_spaces(): scanning left to right, the
    # FIRST space of a run becomes the candidate position; any backslash
    # clears the candidate and skips (protects) the next character; at end
    # of line the candidate (if any) starts the trimmed region.  A lone
    # trailing backslash leaves the line untouched.
    candidate = None
    i = 0
    n = len(line)
    while i < n:
        ch = line[i]
        if ch == " ":
            if candidate is None:
                candidate = i
            i += 1
        elif ch == "\\":
            candidate = None
            i += 2
            if i > n:
                return line  # lone trailing backslash: keep as-is
        else:
            candidate = None
            i += 1
    return line[:candidate] if candidate is not None else line


def _tokenize(line):
    """Split a pattern line into (char, escaped) tokens.

    A backslash escapes the character that follows it.  Returns None for a
    pattern ending in a lone backslash (invalid, never matches).
    """
    tokens = []
    i = 0
    n = len(line)
    while i < n:
        ch = line[i]
        if ch == "\\":
            if i + 1 >= n:
                return None
            tokens.append((line[i + 1], True))
            i += 2
        else:
            tokens.append((ch, False))
            i += 1
    return tokens


def _build_regex(tokens):
    """Translate pattern tokens into a regex source string.

    ``*`` and ``?`` never match '/'.  Bracket expressions never match '/'.
    ``**`` is only special when it forms ``**/`` at the start (or right
    after a '/'), ``/**`` at the end, or the whole pattern; any other run
    of asterisks behaves like ordinary ``*``s that cannot cross '/'.
    """
    out = []
    i = 0
    n = len(tokens)
    while i < n:
        ch, esc = tokens[i]
        if not esc and ch == "*":
            j = i
            while j < n and tokens[j] == ("*", False):
                j += 1
            stars = j - i
            # An escaped '\/' is an escaped literal slash, but wildmatch
            # still treats it as a separator for '**' positioning.
            prev_ok = i == 0 or tokens[i - 1][0] == "/"
            next_ok = j == n or tokens[j][0] == "/"
            if stars >= 2 and prev_ok and next_ok:
                if j < n:
                    # "**/rest": zero or more leading directory levels.
                    out.append("(?:[^/]+/)*")
                    i = j + 1
                else:
                    # "prefix/**" (or bare "**"): everything that follows.
                    out.append(".*")
                    i = j
            else:
                out.append("[^/]*" * stars)
                i = j
        elif not esc and ch == "?":
            out.append("[^/]")
            i += 1
        elif not esc and ch == "[":
            parsed = _parse_class(tokens, i)
            if parsed is None:
                # Unterminated '[': git's wildmatch never matches it.
                return None
            items, negated, end = parsed
            out.append(_class_regex(items, negated))
            i = end
        else:
            out.append(re.escape(ch))
            i += 1
    return "".join(out)


def _parse_class(tokens, start):
    """Parse a bracket expression starting at tokens[start] == ('[', False).

    Returns (items, negated, index_after_closing_bracket) where items is a
    list of ("lit", char) / ("range", lo, hi), or None if unterminated.
    A ']' immediately after '[' (or after the negation mark) is a literal
    member, as in POSIX; '-' at either end of the member list is literal.
    """
    n = len(tokens)
    k = start + 1
    negated = False
    if k < n and tokens[k] in (("!", False), ("^", False)):
        negated = True
        k += 1
    items = []
    first = True
    while k < n:
        if tokens[k] == ("]", False) and not first:
            return items, negated, k + 1
        if (tokens[k] == ("[", False) and k + 1 < n
                and tokens[k + 1] == (":", False)):
            consumed = _try_posix_class(tokens, k, items)
            if consumed is not None:
                k = consumed
                first = False
                continue
        ch = tokens[k][0]
        k += 1
        if k + 1 < n and tokens[k] == ("-", False) and tokens[k + 1] != ("]", False):
            items.append(("range", ch, tokens[k + 1][0]))
            k += 2
        else:
            items.append(("lit", ch))
        first = False
    return None  # unterminated bracket expression


# Bodies of the supported POSIX named classes, safe to concatenate inside a
# regex character class.  None of them contains '/' (a bracket expression
# can never match '/').
_POSIX_CLASSES = {
    "alpha": "a-zA-Z",
    "alnum": "0-9a-zA-Z",
    "digit": "0-9",
    "xdigit": "0-9a-fA-F",
    "upper": "A-Z",
    "lower": "a-z",
    "space": "\\x09-\\x0d\\x20",
    "punct": "\\x21-\\x2e\\x3a-\\x40\\x5b-\\x60\\x7b-\\x7e",
}


def _try_posix_class(tokens, k, items):
    """If tokens[k:] starts with a ``[:name:]`` named class, append a
    ``("class", body)`` item to ``items`` and return the index just past
    the class; otherwise return None, leaving the '[' to be parsed as an
    ordinary member (POSIX: an unknown ``[:foo:]`` is literal characters).
    """
    m = k + 2
    n = len(tokens)
    while m + 1 < n:
        if tokens[m] == (":", False) and tokens[m + 1] == ("]", False):
            name = "".join(t[0] for t in tokens[k + 2:m])
            body = _POSIX_CLASSES.get(name)
            if body is not None:
                items.append(("class", body))
                return m + 2
            return None
        m += 1
    return None


def _class_regex(items, negated):
    """Regex for one bracket expression; it never matches '/'."""

    def enc(ch):
        # Numeric escapes avoid every ambiguity of '-' / ']' / '^' inside
        # a character class.
        o = ord(ch)
        if o < 0x100:
            return "\\x%02x" % o
        if o < 0x10000:
            return "\\u%04x" % o
        return "\\U%08x" % o

    parts = []
    for item in items:
        if item[0] == "class":
            parts.append(item[1])
        elif item[0] == "lit":
            if item[1] == "/":
                continue  # a class can never match '/'
            parts.append(enc(item[1]))
        else:
            lo, hi = ord(item[1]), ord(item[2])
            if lo > hi:
                continue  # reversed range never matches (git wildmatch)
            if lo <= ord("/") <= hi:
                # Split the range so that '/' is excluded.
                if lo < ord("/"):
                    parts.append(enc(chr(lo)) + "-" + enc(chr(ord("/") - 1)))
                if hi > ord("/"):
                    parts.append(enc(chr(ord("/") + 1)) + "-" + enc(chr(hi)))
            else:
                parts.append(enc(chr(lo)) + "-" + enc(chr(hi)))

    if negated:
        return "[^" + "".join(parts) + "/]"
    if not parts:
        return "(?!)"  # nothing left to match (e.g. the class was only '/')
    return "[" + "".join(parts) + "]"
