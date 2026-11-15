"""Gitignore-style pattern matching.

Implements the PATTERN FORMAT section of gitignore(5):
https://git-scm.com/docs/gitignore

All patterns come from a single .gitignore file at the top of the tree.
Matching is case-sensitive.
"""

import re


def _trim_trailing_spaces(line):
    """Strip trailing spaces unless they are quoted with a backslash.

    Mirrors git's trim_trailing_spaces(): a backslash escapes the next
    character, so "foo\\ " keeps its space while "foo   " becomes "foo".
    """
    last_space = None
    i = 0
    while i < len(line):
        c = line[i]
        if c == ' ':
            if last_space is None:
                last_space = i
            i += 1
        elif c == '\\' and i + 1 < len(line):
            i += 2
            last_space = None
        else:
            last_space = None
            i += 1
    if last_space is not None:
        return line[:last_space]
    return line


def _split_segments(body):
    """Split a pattern body into path segments on unescaped '/'."""
    segments = []
    current = []
    i = 0
    while i < len(body):
        c = body[i]
        if c == '\\' and i + 1 < len(body):
            current.append(body[i:i + 2])
            i += 2
        elif c == '/':
            segments.append(''.join(current))
            current = []
            i += 1
        else:
            current.append(c)
            i += 1
    segments.append(''.join(current))
    return segments


def _segment_regex(seg):
    """Translate one path segment of a pattern into a regex fragment.

    '*' and '?' do not match '/', '**' outside its three documented
    positions behaves like regular asterisks, and '\\X' is a literal X.
    """
    out = []
    i = 0
    n = len(seg)
    while i < n:
        c = seg[i]
        if c == '\\' and i + 1 < n:
            out.append(re.escape(seg[i + 1]))
            i += 2
            continue
        if c == '\\':
            out.append(re.escape(c))
            i += 1
            continue
        if c == '*':
            out.append('[^/]*')
            i += 1
            continue
        if c == '?':
            out.append('[^/]')
            i += 1
            continue
        if c == '[':
            j = i + 1
            negated = False
            if j < n and seg[j] in '!^':
                negated = True
                j += 1
            if j < n and seg[j] == ']':
                # "[]" does not start a class; treat '[' literally.
                out.append(re.escape('['))
                i += 1
                continue
            k = j
            while k < n and seg[k] != ']':
                if seg[k] == '\\' and k + 1 < n:
                    k += 2
                    continue
                k += 1
            if k >= n:
                # Unterminated class: '[' is literal.
                out.append(re.escape('['))
                i += 1
                continue
            content = re.sub(r'\\(.)', r'\1', seg[j:k])
            # A class must not match '/'; widen negated classes.
            if negated:
                content += '/'
            out.append('[' + ('^' if negated else '') + content + ']')
            i = k + 1
            continue
        out.append(re.escape(c))
        i += 1
    return ''.join(out)


def _glob_to_regex(body):
    """Translate a whole pattern body into a regex fragment.

    Handles the three documented '**' positions:
      - leading "**/"  matches in all directories (zero or more leading dirs)
      - trailing "/**" matches everything inside a directory
      - middle "/**/"  matches zero or more directories
    Any other '**' acts like regular asterisks.
    """
    segments = _split_segments(body)
    n = len(segments)
    out = []
    idx = 0
    while idx < n:
        seg = segments[idx]
        if seg == '**':
            if n == 1:
                # Bare '**' is regular asterisks: matches anything but '/'.
                out.append('[^/]*')
            elif idx == 0:
                # "**/..." - the separator is consumed by this fragment.
                out.append('(?:[^/]+/)*')
            elif idx == n - 1:
                # ".../**" - separator already emitted before this segment.
                out.append('.*')
            else:
                # ".../**/..." - separator already emitted; this fragment
                # supplies zero or more directory components, each with
                # its own trailing slash.
                out.append('(?:[^/]+/)*')
        else:
            out.append(_segment_regex(seg))
            if idx < n - 1:
                out.append('/')
        idx += 1
    return ''.join(out)


def _parse_rule(line):
    """Parse one .gitignore line into a rule dict, or None to skip it."""
    line = _trim_trailing_spaces(line)
    if not line or line.startswith('#'):
        return None
    negated = line.startswith('!')
    if negated:
        line = line[1:]
    dir_only = line.endswith('/')
    if dir_only:
        line = line[:-1]
    anchored = '/' in line
    if anchored and line.startswith('/'):
        line = line[1:]
    regex = _glob_to_regex(line)
    if not anchored:
        # No separator in the pattern: it may match at any depth.
        regex = '(?:[^/]+/)*' + regex
    return {
        'negated': negated,
        'dir_only': dir_only,
        'regex': re.compile(regex),
    }


def _rule_matches(rule, path, is_dir):
    if rule['dir_only'] and not is_dir:
        return False
    return rule['regex'].fullmatch(path) is not None


def ignored(patterns, path, is_dir=False):
    """Return True when Git would ignore `path` given the .gitignore `patterns`."""
    rules = []
    for line in patterns:
        rule = _parse_rule(line)
        if rule is not None:
            rules.append(rule)

    parts = path.split('/')
    for i in range(1, len(parts) + 1):
        sub = '/'.join(parts[:i])
        # Every ancestor is a directory; only the final component uses is_dir.
        level_is_dir = i < len(parts) or is_dir
        last_match = None
        for rule in rules:
            if _rule_matches(rule, sub, level_is_dir):
                last_match = rule
        excluded = last_match is not None and not last_match['negated']
        if excluded and i < len(parts):
            # Git does not descend into an excluded directory, so nothing
            # under it can be re-included by a later '!' pattern.
            return True
        if i == len(parts):
            return excluded
    return False
