"""A .gitignore-format pattern matcher that reproduces Git's answers.

Only the single top-of-tree `.gitignore` model is supported (see TASK.md):
`patterns` are the ordered lines of one file, `path` is a relative,
`/`-separated path, and matching is purely syntactic and case-sensitive.
"""

import re


def _trim_trailing_spaces(line):
    """Strip trailing spaces unless the first one is backslash-escaped.

    Git's `trim_trailing_spaces` tests only `' '`: a tab is an ordinary
    pattern byte and is never stripped.  A trailing space is ignored
    unless it is quoted with a backslash, so `foo   ` becomes `foo` but
    `foo\\ ` keeps its trailing space.  A space is quoted when the run of
    backslashes immediately before it has odd length.
    """
    end = len(line)
    while end > 0 and line[end - 1] == " ":
        k = end - 1
        backslashes = 0
        while k > 0 and line[k - 1] == "\\":
            backslashes += 1
            k -= 1
        if backslashes % 2 == 1:
            break  # this whitespace char is escaped; keep the rest of the run
        end -= 1
    return line[:end]


def _escape_class_char(ch):
    """Escape a literal character for use inside a regex character class."""
    if ch in "\\]^-[[":
        return "\\" + ch
    return ch


def _class_to_regex(body, start):
    """Translate the character class starting at body[start] (`[...`).

    Returns (regex_fragment, index_after_class).  An unclosed `[` is a
    literal `[`.  Git's wildmatch tests each class token literally against
    the text char BEFORE the following bytes are examined as a `-` range,
    so the LOW endpoint of every range is always a member: a reversed
    range (lo > hi) contributes only the literal `lo`, both in positive
    and negated classes.  The `-]` literal-hyphen rule tests the RAW byte
    after `-`, before any unescaping.  Classes never match `/`: literal
    `/` members are dropped, and a range touching 0x2F keeps only its
    [lo, 0x2E] and [0x30, hi] parts, so positive classes cannot match `/`
    and negated classes exclude `/` via `[^/` alongside every member.  An
    empty positive class becomes a never-match and an empty negated class
    matches any character except `/`.
    """
    n = len(body)
    i = start + 1
    negated = False
    if i < n and body[i] in "!^":
        negated = True
        i += 1
    items = []
    first = True  # a `]` right after `[` (or `[!`) is a literal member
    closed = False
    while i < n:
        ch = body[i]
        if ch == "]" and not first:
            closed = True
            break
        first = False
        if ch == "\\" and i + 1 < n:
            i += 1
            ch = body[i]
        i += 1
        hi = None
        if i < n and body[i] == "-" and i + 1 < n:
            j = i + 1
            if body[j] == "]":
                pass  # raw `-]` makes the `-` an ordinary member
            elif body[j] == "\\":
                if j + 1 < n:
                    j += 1  # unescape the high endpoint like the low one
                    hi = body[j]
                # else: dangling backslash provides no high endpoint
            else:
                hi = body[j]
        if hi is not None:
            i = j + 1
            lo, up = ord(ch), ord(hi)
            if lo > up:
                # reversed range: the range test fails, but the low
                # endpoint was already accepted as a literal token
                if ch != "/":
                    items.append(_escape_class_char(ch))
            elif lo <= 0x2F <= up:
                # a range touching `/` keeps its non-`/` parts only
                if lo <= 0x2E:
                    items.append(_escape_class_char(ch) + "-" + "\x2e")
                if up >= 0x30:
                    items.append("\x30" + "-" + _escape_class_char(hi))
            else:
                items.append(_escape_class_char(ch) + "-" + _escape_class_char(hi))
        else:
            if ch == "/":
                continue  # classes never match `/`
            items.append(_escape_class_char(ch))
    if not closed:
        return re.escape("["), start + 1
    joined = "".join(items)
    end = i + 1
    if negated:
        return "[^/" + joined + "]", end
    if not items:
        return "(?!)", end  # empty positive class matches nothing
    return "[" + joined + "]", end


def _body_to_regex(body):
    """Translate a pattern body (no negation, no anchoring/trailing slash)
    into a regex fragment matched with re.fullmatch against a path."""
    out = []
    i = 0
    n = len(body)
    while i < n:
        ch = body[i]
        if ch == "\\":
            if i + 1 < n:
                out.append(re.escape(body[i + 1]))  # \<char> is literal <char>
                i += 2
            else:
                # an unescaped lone trailing backslash escapes "the next
                # character", which does not exist, so the pattern can
                # never match anything (Fix E)
                out.append("(?!)")
                i += 1
        elif ch == "*":
            j = i
            while j < n and body[j] == "*":
                j += 1
            stars = j - i
            before = i > 0 and body[i - 1] == "/"
            after = j < n and body[j] == "/"
            if stars >= 2 and before and j == n:
                # trailing `/**`: everything inside, not the directory itself
                out.append(".*")
            elif stars >= 2 and (before or i == 0) and after:
                # leading `**/` or middle `/**/`: zero or more directories
                out.append("(?:[^/]+/)*")
                j += 1  # consume the trailing slash
            else:
                # any other run of asterisks: regular `*`s (never cross `/`)
                out.append("[^/]*" * stars)
            i = j
        elif ch == "?":
            out.append("[^/]")
            i += 1
        elif ch == "[":
            fragment, i = _class_to_regex(body, i)
            out.append(fragment)
        else:
            out.append(re.escape(ch))
            i += 1
    return "".join(out)


def _compile(line):
    """Compile one .gitignore line into (negated, dir_only, regex) or None
    for comment/blank lines that can never match."""
    line = _trim_trailing_spaces(line)
    if not line or line.startswith("#"):
        return None  # comment or blank line: matches nothing
    negated = line.startswith("!")
    if negated:
        line = line[1:]
    anchored = line.startswith("/")
    if anchored:
        line = line[1:]
    dir_only = line.endswith("/") and not line.endswith("\\/")
    if dir_only:
        line = line[:-1]
    if not anchored and "/" in line:
        # a separator in the middle anchors the pattern to the tree root
        anchored = True
    if not line:
        return None
    regex = _body_to_regex(line)
    if not anchored:
        # no separator: match the basename at any depth
        regex = "(?:[^/]+/)*" + regex
    return negated, dir_only, re.compile(regex)


def ignored(patterns, path, is_dir=False):
    """Return True iff Git would ignore `path` given these .gitignore lines.

    Follows Git's rule that a path is ignored when one of its ancestor
    directories is ignored: each component prefix is evaluated in turn, the
    last matching pattern decides that prefix's state, and once a prefix is
    excluded nothing below it can be re-included.
    """
    compiled = [c for c in (_compile(p) for p in patterns) if c is not None]
    parts = path.split("/")
    state = False  # the tree root itself is not ignored
    for depth in range(1, len(parts) + 1):
        if state:
            # an ancestor directory is excluded; deeper re-inclusion has no
            # effect ("It is not possible to re-include a file if a parent
            # directory of that file is excluded")
            break
        prefix = "/".join(parts[:depth])
        treat_as_dir = depth < len(parts) or bool(is_dir)
        last = None  # negation flag of the last matching pattern
        for negated, dir_only, rx in compiled:
            if dir_only and not treat_as_dir:
                continue
            if rx.fullmatch(prefix):
                last = negated
        if last is not None:
            state = not last
    return state
