"""Decide whether a backup tool should skip a path, using .gitignore rules.

Implements the "PATTERN FORMAT" section of https://git-scm.com/docs/gitignore.
Matching is case-sensitive. Python standard library only.
"""

import re


def _escaped_run(s, pos):
    """Number of consecutive backslashes immediately before index ``pos``."""
    k = pos - 1
    n = 0
    while k >= 0 and s[k] == '\\':
        n += 1
        k -= 1
    return n


def _trim_trailing_spaces(line):
    """Trailing spaces are ignored unless quoted with a backslash."""
    if not line or not line.endswith(' '):
        return line
    if _escaped_run(line, len(line) - 1) % 2 == 0:
        i = len(line) - 1
        while i >= 0 and line[i] == ' ':
            i -= 1
        return line[:i + 1]
    return line


def _comp_regex(comp):
    """Regex for one pattern component (a single path segment).

    ``*`` and ``?`` never match ``/``; ``[...]`` is a fnmatch-style class
    (``[!...]``/``[^...]`` negates); a backslash quotes the next character;
    runs of asterisks behave like a single ``*``.
    """
    out = []
    i = 0
    n = len(comp)
    while i < n:
        c = comp[i]
        if c == '\\' and i + 1 < n:
            out.append(re.escape(comp[i + 1]))
            i += 2
        elif c == '*':
            while i < n and comp[i] == '*':
                i += 1
            out.append('[^/]*')
        elif c == '?':
            out.append('[^/]')
            i += 1
        elif c == '[':
            j = i + 1
            negated = False
            if j < n and comp[j] in '!^':
                negated = True
                j += 1
            member_start = j
            if j < n and comp[j] == ']':  # leading ] is a literal member
                j += 1
            k = j
            closed = False
            while k < n:
                if comp[k] == '\\':
                    k += 2
                    continue
                if comp[k] == ']':
                    closed = True
                    break
                k += 1
            if not closed or k > n:  # unclosed class: literal [
                out.append(re.escape('['))
                i += 1
            else:
                inner = comp[member_start:k]
                body = []
                m = 0
                while m < len(inner):
                    ch = inner[m]
                    if ch == '\\' and m + 1 < len(inner):
                        body.append(re.escape(inner[m + 1]))
                        m += 2
                    else:
                        # keep alnum and '-' (ranges); escape everything else
                        body.append(
                            ch if (ch.isalnum() or ch == '-')
                            else re.escape(ch)
                        )
                        m += 1
                out.append('[' + ('^' if negated else '') + ''.join(body) + ']')
                i = k + 1
        else:
            out.append(re.escape(c))
            i += 1
    return ''.join(out)


class _Rule:
    __slots__ = ('regex', 'negated', 'must_be_dir')

    def __init__(self, regex, negated, must_be_dir):
        self.regex = regex
        self.negated = negated
        self.must_be_dir = must_be_dir


def _build_regex(components, anchored):
    """Full-path regex for the split (slash-free) components of a pattern."""
    # Collapse runs of '**' components.
    comps = []
    for c in components:
        if c == '**' and comps and comps[-1] == '**':
            continue
        comps.append(c)

    if len(comps) == 1 and comps[0] == '**':
        return '.*'  # '**' alone matches every path

    # A leading '**/' makes the pattern match at any level.
    prefix = ''
    while len(comps) > 1 and comps[0] == '**':
        prefix = '(?:.*/)?'
        comps.pop(0)

    # A trailing '/**' matches everything inside (not the parent itself).
    suffix = ''
    if comps[-1] == '**':
        comps.pop()
        suffix = '/.+'

    # Slash-free patterns match the basename at any level.
    if len(comps) == 1 and not anchored:
        return '(?:.*/)?' + _comp_regex(comps[0])

    regex = prefix
    prev_star_star = False
    for idx, c in enumerate(comps):
        if idx > 0 and not prev_star_star:
            regex += '/'
        if c == '**':  # zero or more directories (consumes the next separator)
            regex += '(?:[^/]+/)*'
            prev_star_star = True
        else:
            regex += _comp_regex(c)
            prev_star_star = False
    return regex + suffix


def _parse(line):
    """Parse one .gitignore line into a _Rule, or None for non-patterns."""
    if line.endswith('\r'):
        line = line[:-1]
    line = _trim_trailing_spaces(line)
    if not line or line.startswith('#'):
        return None  # blank line or comment

    negated = False
    if line.startswith('!'):
        negated = True
        line = line[1:]
        if not line:
            return None

    # Trailing (unescaped) slash: match directories only.
    must_be_dir = False
    while line.endswith('/'):
        if _escaped_run(line, len(line) - 1) % 2 == 1:
            break  # escaped slash: part of the name
        must_be_dir = True
        line = line[:-1]
    if not line:
        return None

    # A separator at the beginning or middle anchors the pattern to the top.
    anchored = False
    if line.startswith('/'):
        anchored = True
        line = line[1:]
        if not line:
            return None
    elif '/' in line:
        anchored = True

    regex = _build_regex(line.split('/'), anchored)
    try:
        return _Rule(re.compile(regex), negated, must_be_dir)
    except re.error:
        return None


def ignored(patterns, path, is_dir=False):
    """Return True when Git would ignore ``path`` given the .gitignore lines.

    ``patterns``: the .gitignore lines, in order, without line endings.
    ``path``: relative to the top of the tree, '/'-separated, never empty,
    no leading/trailing '/'. ``is_dir``: whether ``path`` itself is a
    directory (all its parents are directories).

    Git walks down the tree and never descends into an ignored directory, so
    the last pattern matching each leading directory decides whether we get
    there at all; a path under an excluded directory cannot be re-included.
    """
    rules = [r for r in (_parse(line) for line in patterns) if r is not None]
    parts = path.split('/')
    last = len(parts) - 1
    for i in range(len(parts)):
        prefix = '/'.join(parts[:i + 1])
        cand_is_dir = i != last or is_dir
        matched = None  # last matching pattern wins
        for rule in rules:
            if rule.must_be_dir and not cand_is_dir:
                continue
            if rule.regex.fullmatch(prefix):
                matched = rule
        if matched is not None and not matched.negated:
            return True  # this node (and everything below it) is ignored
    return False
