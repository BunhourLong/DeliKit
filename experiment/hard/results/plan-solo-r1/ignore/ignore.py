"""Gitignore-style pattern matching.

`ignored(patterns, path, is_dir)` answers whether Git would ignore `path`
given the patterns of one `.gitignore` file at the top of the tree.

Pattern semantics follow the PATTERN FORMAT section of
https://git-scm.com/docs/gitignore:

- blank lines and `#` comments match nothing,
- `!` negates; the last matching pattern wins,
- a path under an excluded directory is ignored (a parent directory that is
  excluded cannot be re-included for the files beneath it),
- a trailing `/` restricts the pattern to directories,
- a leading `/`, or a separator anywhere but the very end, anchors the pattern
  to the root; otherwise it matches at any level,
- `*` and `?` never match `/`; `**` has the three documented special forms,
- `[...]` is a character class (`!` or `^` after `[` negates it),
- a backslash escapes the next character, and quotes trailing spaces.
"""

import re


def _tokenize(line):
    """Split a pattern line into (char, escaped) tokens.

    A backslash escapes the character after it. Trailing unescaped spaces are
    dropped, as Git does; a backslash-quoted space is kept.
    """
    tokens = []
    i = 0
    n = len(line)
    while i < n:
        c = line[i]
        if c == "\\" and i + 1 < n:
            tokens.append((line[i + 1], True))
            i += 2
        elif c == "\\":
            tokens.append(("\\", False))
            i += 1
        else:
            tokens.append((c, False))
            i += 1
    while tokens and tokens[-1] == (" ", False):
        tokens.pop()
    return tokens


def _is_x(tok):
    return tok == ("*", False) or tok == ("x", False) or tok == ("X", False)


def _class_body(members):
    """Translate character-class members into the body of a regex class."""
    parts = []
    for ch, esc in members:
        if ch == "-" and not esc:
            parts.append("-")
        elif ch in "]^-\\":
            parts.append("\\" + ch)
        elif ch == "[":
            parts.append("\\[")
        else:
            parts.append(ch)
    return "".join(parts)


def _build_body(tokens):
    """Translate pattern tokens (with any leading `**/` already removed) into
    the body of a regex that is meant to be fullmatched against a path."""
    out = []
    i = 0
    n = len(tokens)
    while i < n:
        c, esc = tokens[i]
        if not esc and c == "*":
            j = i
            while j < n and tokens[j] == ("*", False):
                j += 1
            prev_slash = i > 0 and tokens[i - 1] == ("/", False)
            if j - i >= 2:
                next_slash = j < n and tokens[j] == ("/", False)
                if next_slash and j + 1 < n:
                    # `/**/` (or a `**/` not at the very start): zero or more
                    # directories in between.
                    out.append("(?:[^/]+/)*")
                    i = j + 1
                    continue
                if j == n:
                    if prev_slash:
                        # trailing `/**`: everything inside
                        out.append(".+")
                    else:
                        # bare `**` at the start and end: matches everything,
                        # across directory separators.
                        out.append(".*")
                    i = j
                    continue
            out.append("[^/]*")
            i = j
            continue
        if not esc and c == "?":
            out.append("[^/]")
            i += 1
            continue
        if not esc and c == "[":
            k = i + 1
            negated = False
            if k < n and tokens[k][0] in "!^" and not tokens[k][1]:
                negated = True
                k += 1
            members = []
            closed = False
            first = True
            while k < n:
                ck, esk = tokens[k]
                if not esk and ck == "]" and not first:
                    closed = True
                    k += 1
                    break
                members.append((ck, esk))
                first = False
                k += 1
            if not closed or not members:
                # Unterminated or empty class: a literal `[`.
                out.append("\\[")
                i += 1
                continue
            body = _class_body(members)
            out.append("[" + ("^" if negated else "") + body + "]")
            i = k
            continue
        out.append(re.escape(c))
        i += 1
    return "".join(out)


def _parse(line):
    """Compile one pattern line.

    Returns None when the line matches nothing (blank or comment), else a
    (negated, dir_only, regex) tuple whose regex is to be fullmatched against
    a whole path.
    """
    tokens = _tokenize(line)
    if not tokens:
        return None
    if tokens[0] == ("#", False):
        return None
    negated = False
    if tokens[0] == ("!", False):
        negated = True
        tokens = tokens[1:]
        if not tokens:
            return None
    dir_only = False
    if tokens[-1] == ("/", False):
        dir_only = True
        tokens = tokens[:-1]
        if not tokens:
            return None

    # Anchored when a separator appears at the start or in the middle.
    # (A separator only at the very end was already taken as dir_only.)
    slashes = [j for j, (c, esc) in enumerate(tokens) if c == "/" and not esc]
    anchored = bool(slashes)
    if anchored and tokens[0] == ("/", False):
        tokens = tokens[1:]

    # A leading `**/` makes the rest of the pattern match in every directory.
    globstar_prefix = (
        len(tokens) >= 3
        and tokens[0] == ("*", False)
        and tokens[1] == ("*", False)
        and tokens[2] == ("/", False)
    )
    if globstar_prefix:
        tokens = tokens[3:]
        anchored = False

    body = _build_body(tokens)
    if not body:
        return None
    if anchored:
        # Anchored to the root: match the body against the whole path.
        regex = body
    else:
        # Unanchored, including a leading `**/`: match at any level.
        regex = "(?:[^/]+/)*" + body
    return (negated, dir_only, re.compile(regex))


def _last_match(rules, path, is_dir):
    """Result of the last matching pattern for `path`: True (ignored),
    False (re-included) or None (no pattern matches)."""
    result = None
    for negated, dir_only, rx in rules:
        if dir_only and not is_dir:
            continue
        if rx.fullmatch(path):
            result = not negated
    return result


def ignored(patterns, path, is_dir=False):
    """Whether Git would ignore `path` given these `.gitignore` patterns."""
    rules = [r for r in (_parse(p) for p in patterns) if r is not None]
    comps = path.split("/")
    # If any parent directory is excluded, everything beneath it is ignored.
    for i in range(len(comps) - 1):
        if _last_match(rules, "/".join(comps[: i + 1]), True) is True:
            return True
    return _last_match(rules, path, is_dir) is True
