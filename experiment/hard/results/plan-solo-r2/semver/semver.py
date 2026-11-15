"""npm-style version ranges.

`satisfies(version, range)` and `compare(a, b)` answer exactly what
node-semver (https://github.com/npm/node-semver, the `semver` package npm
uses) answers with its default options: no `loose`, no `includePrerelease`.
An invalid version or range gives `satisfies` False; an invalid version
makes `compare` raise ValueError.

Ranges are parsed the way node-semver parses them: split on `||`, then per
alternative strip build metadata, expand hyphen ranges, glue operators to
their versions, desugar `^`/`~`/x-ranges into plain comparators, and drop
`>=0.0.0` (the same as `*`).  A version with a prerelease only satisfies a
set when some comparator with the same major.minor.patch tuple also has a
prerelease.
"""

import re

_MAX_LENGTH = 256
_MAX_SAFE_INTEGER = 2 ** 53 - 1

# ECMAScript whitespace, matched by \s in node-semver's regexes.
_WS_CHARS = (
    "\t\n\v\f\r "
    "\u00a0\u1680"
    "".join(chr(c) for c in range(0x2000, 0x200B))
    + "\u2028\u2029\u202f\u205f\u3000\ufeff"
)
_WS_RUN = re.compile(
    r"[\t\n\v\f\r \u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff]+"
)

_NUMERIC = r"(?:0|[1-9][0-9]*)"
_PRERELEASE_ID = r"(?:[0-9]*[a-zA-Z-][0-9a-zA-Z-]*|" + _NUMERIC + r")"
_PRERELEASE = r"(?:-(?:%s(?:\.%s)*))" % (_PRERELEASE_ID, _PRERELEASE_ID)
_BUILD_ID = r"[0-9a-zA-Z-]+"
_BUILD = r"(?:\+%s(?:\.%s)*)" % (_BUILD_ID, _BUILD_ID)

# Strict (non-loose) full version: v? major.minor.patch (-pre)? (+build)?
_FULL = re.compile(
    r"v?(?P<major>%s)\.(?P<minor>%s)\.(?P<patch>%s)"
    r"(?:-(?P<pre>%s(?:\.%s)*))?%s?"
    % (_NUMERIC, _NUMERIC, _NUMERIC, _PRERELEASE_ID, _PRERELEASE_ID, _BUILD)
)

# Strict comparator: an optional operator glued to a full version.
_COMPARATOR = re.compile(
    r"((?:<|>)?=?)\s*(?P<ver>v?%s\.%s\.%s%s?%s?)"
    % (_NUMERIC, _NUMERIC, _NUMERIC, _PRERELEASE, _BUILD)
)

# The pieces below mirror node-semver's internal/re.js tokens.
_XID = r"(?:0|[1-9][0-9]*|x|X|\*)"


def _xplain(suffix):
    """XRANGEPLAIN with group names suffixed by `suffix`."""
    M, m, p, pre = ("M", "m", "p", "pre") if not suffix else (
        "M" + suffix, "m" + suffix, "p" + suffix, "pre" + suffix)
    return (
        r"[v=\s]*(?P<%s>%s)(?:\.(?P<%s>%s)"
        r"(?:\.(?P<%s>%s)(?:-(?P<%s>%s(?:\.%s)*))?%s?)?)?"
        % (M, _XID, m, _XID, p, _XID, pre, _PRERELEASE_ID, _PRERELEASE_ID, _BUILD)
    )


_RE_HYPHEN = re.compile(
    r"^\s*(?P<from>%s)\s+-\s+(?P<to>%s)\s*$"
    % (_xplain("1"), _xplain("2"))
)
_RE_TILDE = re.compile(r"^(?:~>?)[v=\s]*" + _xplain("") + r"$")
_RE_CARET = re.compile(r"^(?:\^)[v=\s]*" + _xplain("") + r"$")
_RE_XRANGE = re.compile(r"^(?P<gtlt>(?:<|>)?=?)\s*" + _xplain("") + r"$")
_RE_STAR = re.compile(r"(?:<|>)?=?\s*\*")
_RE_GTE0 = re.compile(r"^\s*>=\s*0\.0\.0\s*$")
_RE_BUILD_STRIP = re.compile(_BUILD)
_RE_TILDE_TRIM = re.compile(r"(\s*)(?:~>?)\s+")
_RE_CARET_TRIM = re.compile(r"(\s*)\^\s+")
_RE_OP_WS = re.compile(r"((?:<|>)?=)\s+")
_RE_BARE_OP_WS = re.compile(r"([<>])\s+")


class _InvalidRange(Exception):
    """The range string is not a valid npm range."""


class _Version:
    __slots__ = ("major", "minor", "patch", "prerelease", "text")

    def __init__(self, major, minor, patch, prerelease, text):
        self.major = major
        self.minor = minor
        self.patch = patch
        self.prerelease = prerelease  # list of ints and/or strings
        self.text = text              # formatted without build metadata


class _Comparator:
    __slots__ = ("op", "ver")

    def __init__(self, op, ver):
        self.op = op  # '', '<', '<=', '>', '>=' ('' and '=' both mean equal)
        self.ver = ver  # _Version, or None for the "any" comparator

    @property
    def value(self):
        if self.ver is None:
            return ""
        return self.op + self.ver.text


def satisfies(version, range):
    """True when node-semver would say `version` satisfies `range`."""
    try:
        sets = _parse_range(range)
    except _InvalidRange:
        return False
    ver = _parse_version(version)
    if ver is None:
        return False
    return any(_set_matches(comparators, ver) for comparators in sets)


def compare(a, b):
    """Compare two versions: -1, 0 or 1, like semver.compare in node."""
    va = _parse_version(a)
    if va is None:
        raise ValueError("invalid version: %r" % (a,))
    vb = _parse_version(b)
    if vb is None:
        raise ValueError("invalid version: %r" % (b,))
    return _compare(va, vb)


def _parse_version(text):
    if not isinstance(text, str) or len(text) > _MAX_LENGTH:
        return None
    match = _FULL.fullmatch(_WS_RUN.sub(" ", text).strip(_WS_CHARS))
    if match is None:
        return None
    major = int(match.group("major"))
    minor = int(match.group("minor"))
    patch = int(match.group("patch"))
    if max(major, minor, patch) > _MAX_SAFE_INTEGER:
        return None
    prerelease = []
    if match.group("pre") is not None:
        for ident in match.group("pre").split("."):
            if ident.isascii() and ident.isdigit():
                num = int(ident)
                prerelease.append(num if num < _MAX_SAFE_INTEGER else ident)
            else:
                prerelease.append(ident)
    text_version = "%d.%d.%d" % (major, minor, patch)
    if prerelease:
        text_version += "-" + ".".join(str(i) for i in prerelease)
    return _Version(major, minor, patch, prerelease, text_version)


def _compare(a, b):
    if a.major != b.major:
        return -1 if a.major < b.major else 1
    if a.minor != b.minor:
        return -1 if a.minor < b.minor else 1
    if a.patch != b.patch:
        return -1 if a.patch < b.patch else 1
    return _compare_prerelease(a.prerelease, b.prerelease)


def _compare_prerelease(a, b):
    # NOT having a prerelease ranks higher than having one.
    if not a and not b:
        return 0
    if not a:
        return 1
    if not b:
        return -1
    for x, y in zip(a, b):
        order = _compare_identifiers(x, y)
        if order:
            return order
    if len(a) != len(b):
        return -1 if len(a) < len(b) else 1
    return 0


def _compare_identifiers(a, b):
    # Numeric identifiers compare numerically and rank below alphanumeric
    # ones; alphanumeric identifiers compare code point by code point.
    a_num = isinstance(a, int) or (isinstance(a, str) and a.isascii() and a.isdigit())
    b_num = isinstance(b, int) or (isinstance(b, str) and b.isascii() and b.isdigit())
    if a_num and b_num:
        av, bv = int(a), int(b)
        return (av > bv) - (av < bv)
    if a_num:
        return -1
    if b_num:
        return 1
    return (a > b) - (a < b)


def _is_x(ident):
    return not ident or ident.lower() == "x" or ident == "*"


def _parse_range(range):
    """Parse a range into a list of alternative comparator sets."""
    if not isinstance(range, str):
        raise _InvalidRange(repr(range))
    raw = _WS_RUN.sub(" ", range).strip(_WS_CHARS)
    sets = []
    for piece in raw.split("||"):
        sets.append(_parse_alternative(piece.strip(_WS_CHARS)))
    sets = [s for s in sets if s]
    if not sets:
        raise _InvalidRange(repr(range))
    if len(sets) > 1:
        # Drop null sets (`>*`); if some alternative is just `*`, the whole
        # range is `*`.
        first = sets[0]
        sets = [s for s in sets if s[0].value != "<0.0.0-0"]
        if not sets:
            sets = [first]
        elif len(sets) > 1:
            for s in sets:
                if len(s) == 1 and s[0].ver is None:
                    sets = [s]
                    break
    return sets


def _parse_alternative(piece):
    """Parse one `||` alternative into comparators (node's parseRange)."""
    piece = _RE_BUILD_STRIP.sub("", piece)
    piece = _replace_hyphen(piece)
    piece = _trim_comparator_whitespace(piece)
    piece = _RE_TILDE_TRIM.sub(r"\1~", piece)
    piece = _RE_CARET_TRIM.sub(r"\1^", piece)
    desugared = [_desugar(token) for token in piece.split(" ")]
    joined = " ".join(desugared)
    tokens = joined.split() if joined.strip() else [""]
    tokens = [_RE_GTE0.sub("", token) for token in tokens]
    comparators = []
    for token in tokens:
        comparator = _make_comparator(token)
        if comparator.value == "<0.0.0-0":
            return [comparator]  # a null set poisons the whole alternative
        comparators.append(comparator)
    if len(comparators) > 1:
        # `*` AND-ed with real comparators is redundant.
        comparators = [c for c in comparators if c.ver is not None] or comparators
    return comparators


def _desugar(token):
    """node's parseComparator for one space-separated token."""
    token = _RE_BUILD_STRIP.sub("", token)
    token = _map_pieces(token, _replace_caret)
    token = _map_pieces(token, _replace_tilde)
    token = _map_pieces(token, _replace_xrange)
    return _RE_STAR.sub("", token, count=1)


def _map_pieces(token, fn):
    parts = token.split() or [""]
    return " ".join(fn(part) for part in parts)


def _trim_comparator_whitespace(piece):
    """Glue `<`, `<=`, `>`, `>=` and `=` to the version that follows."""
    piece = _RE_OP_WS.sub(r"\1", piece)
    return _RE_BARE_OP_WS.sub(r"\1", piece)


def _replace_hyphen(piece):
    """`1.2.3 - 2.3.4` => `>=1.2.3 <=2.3.4`; partial ends become x-ranges."""
    match = _RE_HYPHEN.match(piece)
    if match is None:
        return piece
    from_ = _hyphen_lower(
        match.group("from"), match.group("M1"), match.group("m1"),
        match.group("p1"), match.group("pre1"))
    to = _hyphen_upper(
        match.group("to"), match.group("M2"), match.group("m2"),
        match.group("p2"), match.group("pre2"))
    return ("%s %s" % (from_, to)).strip()


def _hyphen_lower(text, M, m, p, pre):
    if _is_x(M):
        return ""
    if _is_x(m):
        return ">=%s.0.0" % M
    if _is_x(p):
        return ">=%s.%s.0" % (M, m)
    return ">=" + text


def _hyphen_upper(text, M, m, p, pre):
    if _is_x(M):
        return ""
    if _is_x(m):
        return "<%d.0.0-0" % (int(M) + 1)
    if _is_x(p):
        return "<%s.%d.0-0" % (M, int(m) + 1)
    if pre is not None:
        return "<=%s.%s.%s-%s" % (M, m, p, pre)
    return "<=" + text


def _replace_tilde(token):
    match = _RE_TILDE.match(token)
    if match is None:
        return token
    M, m, p, pre = (match.group("M"), match.group("m"),
                    match.group("p"), match.group("pre"))
    if _is_x(M):
        return ""
    if _is_x(m):
        return ">=%s.0.0 <%d.0.0-0" % (M, int(M) + 1)
    if _is_x(p):
        return ">=%s.%s.0 <%s.%d.0-0" % (M, m, M, int(m) + 1)
    if pre is not None:
        return ">=%s.%s.%s-%s <%s.%d.0-0" % (M, m, p, pre, M, int(m) + 1)
    return ">=%s.%s.%s <%s.%d.0-0" % (M, m, p, M, int(m) + 1)


def _replace_caret(token):
    match = _RE_CARET.match(token)
    if match is None:
        return token
    M, m, p, pre = (match.group("M"), match.group("m"),
                    match.group("p"), match.group("pre"))
    if _is_x(M):
        return ""
    if _is_x(m):
        return ">=%s.0.0 <%d.0.0-0" % (M, int(M) + 1)
    if _is_x(p):
        if M == "0":
            return ">=0.%s.0 <0.%d.0-0" % (m, int(m) + 1)
        return ">=%s.%s.0 <%d.0.0-0" % (M, m, int(M) + 1)
    if pre is not None:
        if M == "0":
            if m == "0":
                return ">=0.0.%s-%s <0.0.%d-0" % (p, pre, int(p) + 1)
            return ">=0.%s.%s-%s <0.%d.0-0" % (m, p, pre, int(m) + 1)
        return ">=%s.%s.%s-%s <%d.0.0-0" % (M, m, p, pre, int(M) + 1)
    if M == "0":
        if m == "0":
            return ">=0.0.%s <0.0.%d-0" % (p, int(p) + 1)
        return ">=0.%s.%s <0.%d.0-0" % (m, p, int(m) + 1)
    return ">=%s.%s.%s <%d.0.0-0" % (M, m, p, int(M) + 1)


def _invalid_x_order(M, m, p):
    return (_is_x(M) and not _is_x(m)) or (_is_x(m) and p and not _is_x(p))


def _replace_xrange(token):
    match = _RE_XRANGE.match(token)
    if match is None:
        return token
    gtlt = match.group("gtlt")
    M, m, p = match.group("M"), match.group("m"), match.group("p")
    if _invalid_x_order(M, m, p):
        return token  # e.g. `1.x.3`; it fails comparator parsing later
    xM = _is_x(M)
    xm = xM or _is_x(m)
    xp = xm or _is_x(p)
    if gtlt == "=" and xp:
        gtlt = ""
    if xM:
        if gtlt in (">", "<"):
            return "<0.0.0-0"  # nothing is allowed
        return "*"  # nothing is forbidden
    if gtlt and xp:
        # We know patch is an x; replace x with 0.
        if xm:
            m = "0"
        p = "0"
        if gtlt == ">":
            # >1 => >=2.0.0, >1.2 => >=1.3.0
            gtlt = ">="
            if xm:
                M, m = str(int(M) + 1), "0"
            else:
                m = str(int(m) + 1)
        elif gtlt == "<=":
            # <=0.7.x is actually <0.8.0; <=7.x is actually <8.0.0
            gtlt = "<"
            if xm:
                M = str(int(M) + 1)
            else:
                m = str(int(m) + 1)
        pr = "-0" if gtlt == "<" else ""
        return "%s%s.%s.%s%s" % (gtlt, M, m, p, pr)
    if xm:
        return ">=%s.0.0 <%d.0.0-0" % (M, int(M) + 1)
    if xp:
        return ">=%s.%s.0 <%s.%d.0-0" % (M, m, M, int(m) + 1)
    return token


def _make_comparator(token):
    if token == "":
        return _Comparator("", None)  # the "any" comparator
    match = _COMPARATOR.fullmatch(token)
    if match is None:
        raise _InvalidRange(repr(token))
    op = match.group(1) or ""
    if op == "=":
        op = ""
    ver = _parse_version(match.group("ver"))
    if ver is None:
        raise _InvalidRange(repr(token))
    return _Comparator(op, ver)


def _set_matches(comparators, ver):
    for comparator in comparators:
        if not _comparator_test(comparator, ver):
            return False
    if ver.prerelease:
        # A prerelease version only satisfies a set if some comparator with
        # the same major.minor.patch tuple also has a prerelease.
        for comparator in comparators:
            other = comparator.ver
            if other is None:
                continue
            if other.prerelease and (other.major, other.minor, other.patch) == (
                    ver.major, ver.minor, ver.patch):
                return True
        return False
    return True


def _comparator_test(comparator, ver):
    if comparator.ver is None:
        return True
    order = _compare(ver, comparator.ver)
    op = comparator.op
    if op == "":
        return order == 0
    if op == ">":
        return order > 0
    if op == ">=":
        return order >= 0
    if op == "<":
        return order < 0
    return order <= 0  # '<='
