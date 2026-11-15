"""npm-compatible semantic versioning: satisfies() and compare().

Implements SemVer 2.0.0 parsing plus node-semver (the `semver` npm package)
range grammar with default options: strict parsing, no `loose`, and
`includePrerelease: false`.

Build metadata is parsed but ignored for all comparisons, exactly as in
node-semver.
"""

import re

__all__ = ["satisfies", "compare"]

MAX_LENGTH = 256
MAX_SAFE_INTEGER = 9007199254740991

# ---------------------------------------------------------------------------
# Regex source fragments, mirroring node-semver's internal/re.js (strict mode).
# ---------------------------------------------------------------------------

# 0, or a non-zero digit followed by digits (no leading zeros).
_NUM = r"0|[1-9]\d*"
# Digits then a letter/hyphen, then letters/digits/hyphens.
_NONNUM = r"\d*[a-zA-Z-][a-zA-Z0-9-]*"
# A prerelease identifier: non-numeric first (it subsumes numeric).
_PREID = "(?:" + _NONNUM + "|" + _NUM + ")"
# One build metadata identifier.
_BUILDID = r"[a-zA-Z0-9-]+"


def _prerelease(name):
    """`-identifiers` with the identifier list captured as `name`."""
    return r"(?:-(?P<%s>%s(?:\.%s)*))" % (name, _PREID, _PREID)


def _build(name):
    """`+identifiers` with the identifier list captured as `name`."""
    return r"(?:\+(?P<%s>%s(?:\.%s)*))" % (name, _BUILDID, _BUILDID)


# major.minor.patch, each a strict numeric identifier.
_MAIN = r"(?P<M>%s)\.(?P<m>%s)\.(?P<p>%s)" % (_NUM, _NUM, _NUM)

# v?major.minor.patch(-prerelease)?(+build)?
_FULLPLAIN = "v?" + _MAIN + _prerelease("pr") + "?" + _build("b") + "?"
_FULL_RE = re.compile(r"^" + _FULLPLAIN + r"\Z", re.ASCII)

# Loose form used only by the whitespace-trimming step (never for validation).
_MAINLOOSE = r"(?P<lM>\d+)\.(?P<lm>\d+)\.(?P<lp>\d+)"
_PRELOOSE = r"(?:-?(?P<lpr>%s(?:\.%s)*))" % (_PREID, _PREID)
_LOOSEPLAIN = r"[v=\s]*" + _MAINLOOSE + _PRELOOSE + "?" + _build("lb") + "?"

# `x`, `X` or `*`, or a strict numeric identifier.
_XID = "(?:" + _NUM + r"|x|X|\*)"


def _xplain(pre=""):
    """XRANGEPLAIN: partial version `[v=\\s]*id(.id(.id(-pr)?(build)?)?)?`.

    Group names are prefixed with `pre` so the fragment can be embedded twice
    (hyphen ranges capture a left and a right side).
    """
    return (
        r"[v=\s]*(?P<%sM>%s)"
        r"(?:\.(?P<%sm>%s)"
        r"(?:\.(?P<%sp>%s)"
        r"(?:%s)?"
        r"%s?"
        r")?)?" % (
            pre, _XID,
            pre, _XID,
            pre, _XID,
            _prerelease(pre + "pr"),
            _build(pre + "b"),
        )
    )


_GTLT = r"(?P<op>(?:<|>)?=?)"

TILDE_RE = re.compile(r"^(?:~>?)" + _xplain() + r"\Z", re.ASCII)
CARET_RE = re.compile(r"^(?:\^)" + _xplain() + r"\Z", re.ASCII)
XRANGE_RE = re.compile(r"^" + _GTLT + r"\s*" + _xplain() + r"\Z", re.ASCII)

HYPHENRANGE_RE = re.compile(
    r"^\s*(?P<from>" + _xplain("f") + r")\s+-\s+(?P<to>" + _xplain("t") + r")\s*\Z",
    re.ASCII,
)

# `> 1.2.3` => `>1.2.3` (whitespace removed between operator and version).
_COMPARATORTRIM_RE = re.compile(
    r"(?P<ws>\s*)" + _GTLT + r"\s*(?P<ver>"
    + _LOOSEPLAIN + "|" + _xplain() + r")",
    re.ASCII,
)

# `1.2.3 ~ 1.4` => `1.2.3 ~1.4` so tilde sticks to its version for splitting.
_TILDETRIM_RE = re.compile(r"(?P<ws>\s*)~>?\s+", re.ASCII)
_CARETTRIM_RE = re.compile(r"(?P<ws>\s*)\^\s+", re.ASCII)

# Build metadata stripped from ranges before any other processing.
_BUILD_GLOBAL_RE = re.compile(r"(?:\+(?P<bld>%s(?:\.%s)*))" % (_BUILDID, _BUILDID),
                              re.ASCII)

# Comparators: `<op>version`, or the empty string meaning "any version".
_COMPARATOR_RE = re.compile(
    r"^" + _GTLT + r"\s*(?P<v>v?" + _MAIN + _prerelease("cpr") + "?"
    + _build("cb") + r"?)\Z|^(?P<empty>)\Z",
    re.ASCII,
)

# `*` and operator'd stars are removed entirely (they forbid nothing).
_STAR_RE = re.compile(r"(<|>)?=?\s*\*", re.ASCII)

# `>=0.0.0` is equivalent to `*`.
_GTE0_RE = re.compile(r"^\s*>=\s*0\.0\.0\s*\Z", re.ASCII)

# A version-length guard for range strings is not applied by node-semver;
# only SemVer strings are length-checked (MAX_LENGTH).


def _is_x(identifier):
    """isX from node-semver: missing, `x`, `X` or `*` all mean "any"."""
    return not identifier or identifier.lower() == "x" or identifier == "*"


def _norm_ws(s):
    """JS `s.trim().replace(/\s+/g, ' ')`."""
    return " ".join(s.split())


# ---------------------------------------------------------------------------
# SemVer parsing and comparison
# ---------------------------------------------------------------------------

class SemVer(object):
    """A parsed, validated semantic version (build metadata ignored)."""

    __slots__ = ("major", "minor", "patch", "prerelease", "build", "raw",
                 "version")

    def __init__(self, version):
        if not isinstance(version, str):
            raise ValueError("Invalid version. Must be a string.")
        if len(version) > MAX_LENGTH:
            raise ValueError("version is longer than %d characters" % MAX_LENGTH)
        m = _FULL_RE.match(version.strip())
        if not m:
            raise ValueError("Invalid Version: %s" % version)
        self.raw = version
        self.major = int(m.group("M"))
        self.minor = int(m.group("m"))
        self.patch = int(m.group("p"))
        for value in (self.major, self.minor, self.patch):
            if value > MAX_SAFE_INTEGER or value < 0:
                raise ValueError("Invalid version component")
        if m.group("pr"):
            self.prerelease = [
                self._numberify(identifier)
                for identifier in m.group("pr").split(".")
            ]
        else:
            self.prerelease = []
        self.build = m.group("b").split(".") if m.group("b") else []
        self.version = self._format()

    @staticmethod
    def _numberify(identifier):
        if re.fullmatch(r"[0-9]+", identifier):
            num = int(identifier)
            if 0 <= num < MAX_SAFE_INTEGER:
                return num
        return identifier

    def _format(self):
        out = "%d.%d.%d" % (self.major, self.minor, self.patch)
        if self.prerelease:
            out += "-" + ".".join(str(i) for i in self.prerelease)
        return out

    def compare(self, other):
        if other.version == self.version:
            return 0
        main = self.compare_main(other)
        return main if main else self.compare_pre(other)

    def compare_main(self, other):
        for a, b in ((self.major, other.major),
                     (self.minor, other.minor),
                     (self.patch, other.patch)):
            if a < b:
                return -1
            if a > b:
                return 1
        return 0

    def compare_pre(self, other):
        # NOT having a prerelease is > having one.
        if self.prerelease and not other.prerelease:
            return -1
        if not self.prerelease and other.prerelease:
            return 1
        if not self.prerelease and not other.prerelease:
            return 0
        for i in range(max(len(self.prerelease), len(other.prerelease))):
            a = self.prerelease[i] if i < len(self.prerelease) else None
            b = other.prerelease[i] if i < len(other.prerelease) else None
            if a is None and b is None:
                return 0
            if b is None:
                return 1
            if a is None:
                return -1
            if a == b:
                continue
            return _compare_identifiers(a, b)
        return 0


def _is_numeric_id(identifier):
    return isinstance(identifier, str) and re.fullmatch(r"[0-9]+", identifier)


def _compare_identifiers(a, b):
    anum = isinstance(a, int) or _is_numeric_id(a)
    bnum = isinstance(b, int) or _is_numeric_id(b)
    if anum and bnum:
        ai = int(a)
        bi = int(b)
        if ai == bi:
            return 0
        return -1 if ai < bi else 1
    if anum and not bnum:
        return -1
    if bnum and not anum:
        return 1
    if a == b:
        return 0
    return -1 if str(a) < str(b) else 1


def _parse_version(version):
    return SemVer(version)


def _cmp(a, op, b):
    """node-semver's cmp: apply `op` to already-parsed versions."""
    c = a.compare(b)
    if op == "" or op == "=":
        return c == 0
    if op == "<":
        return c < 0
    if op == "<=":
        return c <= 0
    if op == ">":
        return c > 0
    if op == ">=":
        return c >= 0
    raise ValueError("invalid operator: %s" % op)


# ---------------------------------------------------------------------------
# Comparator
# ---------------------------------------------------------------------------

_ANY = object()  # sentinel for the "matches everything" comparator


class Comparator(object):
    def __init__(self, comp):
        comp = _norm_ws(comp)
        m = _COMPARATOR_RE.match(comp)
        if not m:
            raise ValueError("Invalid comparator: %s" % comp)
        self.operator = m.group("op") if m.group("op") is not None else ""
        if self.operator == "=":
            self.operator = ""
        if m.group("v") is None:
            self.semver = _ANY
        else:
            self.semver = SemVer(m.group("v"))
        if self.semver is _ANY:
            self.value = ""
        else:
            self.value = self.operator + self.semver.version

    def test(self, version):
        if self.semver is _ANY:
            return True
        return _cmp(version, self.operator, self.semver)


def _is_null_set(comp):
    return comp.value == "<0.0.0-0"


def _is_any(comp):
    return comp.value == ""


# ---------------------------------------------------------------------------
# Range desugaring (port of node-semver's ranges.js, default options)
# ---------------------------------------------------------------------------

def _replace_tilde(comp):
    m = TILDE_RE.match(comp)
    if not m:
        return comp
    M, mnr, p, pr = m.group("M"), m.group("m"), m.group("p"), m.group("pr")
    if _is_x(M):
        return ""
    if _is_x(mnr):
        return ">=%s.0.0 <%d.0.0-0" % (M, int(M) + 1)
    if _is_x(p):
        return ">=%s.%s.0 <%s.%d.0-0" % (M, mnr, M, int(mnr) + 1)
    if pr:
        return ">=%s.%s.%s-%s <%s.%d.0-0" % (M, mnr, p, pr, M, int(mnr) + 1)
    return ">=%s.%s.%s <%s.%d.0-0" % (M, mnr, p, M, int(mnr) + 1)


def _replace_caret(comp):
    m = CARET_RE.match(comp)
    if not m:
        return comp
    M, mnr, p, pr = m.group("M"), m.group("m"), m.group("p"), m.group("pr")
    if _is_x(M):
        return ""
    if _is_x(mnr):
        return ">=%s.0.0 <%d.0.0-0" % (M, int(M) + 1)
    if _is_x(p):
        if M == "0":
            return ">=0.%s.0 <0.%d.0-0" % (mnr, int(mnr) + 1)
        return ">=%s.%s.0 <%d.0.0-0" % (M, mnr, int(M) + 1)
    if pr:
        if M == "0":
            if mnr == "0":
                return ">=0.0.%s-%s <0.0.%d-0" % (p, pr, int(p) + 1)
            return ">=0.%s.%s-%s <0.%d.0-0" % (mnr, p, pr, int(mnr) + 1)
        return ">=%s.%s.%s-%s <%d.0.0-0" % (M, mnr, p, pr, int(M) + 1)
    if M == "0":
        if mnr == "0":
            return ">=0.0.%s <0.0.%d-0" % (p, int(p) + 1)
        return ">=0.%s.%s <0.%d.0-0" % (mnr, p, int(mnr) + 1)
    return ">=%s.%s.%s <%d.0.0-0" % (M, mnr, p, int(M) + 1)


def _invalid_x_range_order(M, mnr, p):
    return (_is_x(M) and not _is_x(mnr)) or (_is_x(mnr) and p and not _is_x(p))


def _replace_xrange(comp):
    m = XRANGE_RE.match(comp)
    if not m:
        return comp
    gtlt = m.group("op")
    M, mnr, p = m.group("M"), m.group("m"), m.group("p")
    if _invalid_x_range_order(M, mnr, p):
        return comp
    xM = _is_x(M)
    xm = xM or _is_x(mnr)
    xp = xm or _is_x(p)
    any_x = xp

    if gtlt == "=" and any_x:
        gtlt = ""

    # Default options: includePrerelease is false, so any matched prerelease
    # on a partial x-range is discarded (node-semver overwrites `pr` here).
    pr = ""

    if xM:
        if gtlt == ">" or gtlt == "<":
            ret = "<0.0.0-0"  # nothing is allowed
        else:
            ret = "*"  # nothing is forbidden
    elif gtlt and any_x:
        if xm:
            mnr = "0"
        p = "0"
        if gtlt == ">":
            # >1 => >=2.0.0, >1.2 => >=1.3.0
            gtlt = ">="
            if xm:
                M = str(int(M) + 1)
                mnr = "0"
                p = "0"
            else:
                mnr = str(int(mnr) + 1)
                p = "0"
        elif gtlt == "<=":
            # <=0.7.x is actually <0.8.0, <=7.x is <8.0.0
            gtlt = "<"
            if xm:
                M = str(int(M) + 1)
            else:
                mnr = str(int(mnr) + 1)
        pr = "-0" if gtlt == "<" else ""
        ret = "%s%s.%s.%s%s" % (gtlt, M, mnr, p, pr)
    elif xm:
        ret = ">=%s.0.0 <%d.0.0-0" % (M, int(M) + 1)
    elif xp:
        ret = ">=%s.%s.0 <%s.%d.0-0" % (M, mnr, M, int(mnr) + 1)
    else:
        ret = comp  # full version passes through unchanged

    return ret


def _replace_stars(comp):
    """`*` (and operator'd stars) forbid nothing; remove them entirely."""
    return _STAR_RE.sub("", " ".join(comp.split())).strip()


def _replace_gte0(comp):
    """`>=0.0.0` is equivalent to `*`."""
    return _GTE0_RE.sub("", " ".join(comp.split())).strip()


def _hyphen_replace(m):
    fM, fm, fp, fpr = m.group("fM"), m.group("fm"), m.group("fp"), m.group("fpr")
    tM, tm, tp, tpr = m.group("tM"), m.group("tm"), m.group("tp"), m.group("tpr")
    if _is_x(fM):
        frm = ""
    elif _is_x(fm):
        frm = ">=%s.0.0" % fM
    elif _is_x(fp):
        frm = ">=%s.%s.0" % (fM, fm)
    elif fpr:
        frm = ">=%s" % m.group("from")
    else:
        frm = ">=%s" % m.group("from")
    if _is_x(tM):
        to = ""
    elif _is_x(tm):
        to = "<%d.0.0-0" % (int(tM) + 1)
    elif _is_x(tp):
        to = "<%s.%d.0-0" % (tM, int(tm) + 1)
    elif tpr:
        to = "<=%s" % m.group("to")
    else:
        to = "<=%s" % m.group("to")
    return (frm + " " + to).strip()


def _comparator_trim_replace(m):
    return (m.group("ws") or "") + (m.group("op") or "") + (m.group("ver") or "")


def _tilde_trim_replace(m):
    return (m.group("ws") or "") + "~"


def _caret_trim_replace(m):
    return (m.group("ws") or "") + "^"


def _parse_comparator(comp):
    """parseComparator from node-semver: one space-free token to comparators."""
    comp = _BUILD_GLOBAL_RE.sub("", comp)
    comp = " ".join(_replace_caret(c) for c in re.split(r"\s+", comp.strip()))
    comp = " ".join(_replace_tilde(c) for c in re.split(r"\s+", comp.strip()))
    comp = " ".join(_replace_xrange(c) for c in re.split(r"\s+", comp))
    comp = _replace_stars(comp)
    return comp


class Range(object):
    def __init__(self, range_str):
        raw = _norm_ws(range_str)
        sets = []
        for piece in raw.split("||"):
            parsed = self._parse_range(piece.strip())
            if parsed:
                sets.append(parsed)
        if not sets:
            raise ValueError("Invalid SemVer Range: %s" % raw)
        if len(sets) > 1:
            first = sets[0]
            sets = [c for c in sets if not _is_null_set(c[0])]
            if not sets:
                sets = [first]
            elif len(sets) > 1:
                for c in sets:
                    if len(c) == 1 and _is_any(c[0]):
                        sets = [c]
                        break
        self.set = sets

    @staticmethod
    def _parse_range(rng):
        # strip build metadata so it can't bleed into versions
        rng = _BUILD_GLOBAL_RE.sub("", rng)
        # `1.2.3 - 1.2.4` => `>=1.2.3 <=1.2.4`
        rng = HYPHENRANGE_RE.sub(_hyphen_replace, rng)
        # `> 1.2.3 < 1.2.5` => `>1.2.3 <1.2.5`
        rng = _COMPARATORTRIM_RE.sub(_comparator_trim_replace, rng)
        # `~ 1.2.3` => `~1.2.3`
        rng = _TILDETRIM_RE.sub(_tilde_trim_replace, rng)
        # `^ 1.2.3` => `^1.2.3`
        rng = _CARETTRIM_RE.sub(_caret_trim_replace, rng)

        tokens = rng.split(" ")
        joined = " ".join(_parse_comparator(t) for t in tokens)
        token_list = re.split(r"\s+", joined)
        token_list = [_replace_gte0(t) for t in token_list]

        range_map = {}
        comparators = [Comparator(t) for t in token_list]
        for comp in comparators:
            if _is_null_set(comp):
                return [comp]
            range_map[comp.value] = comp
        if len(range_map) > 1 and "" in range_map:
            del range_map[""]
        return list(range_map.values())

    def test(self, version):
        if not version:
            return False
        if isinstance(version, str):
            try:
                version = SemVer(version)
            except ValueError:
                return False
        for comparator_set in self.set:
            if _test_set(comparator_set, version):
                return True
        return False


def _test_set(comparator_set, version):
    for comp in comparator_set:
        if not comp.test(version):
            return False

    if version.prerelease:  # includePrerelease defaults to false
        # A prerelease version only satisfies a set if some comparator in the
        # set carries a prerelease with the same [major, minor, patch] tuple.
        for comp in comparator_set:
            if comp.semver is _ANY:
                continue
            if comp.semver.prerelease:
                allowed = comp.semver
                if (allowed.major == version.major
                        and allowed.minor == version.minor
                        and allowed.patch == version.patch):
                    return True
        return False
    return True


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def satisfies(version, range_str):
    """Same answer as `semver.satisfies(version, range)` in node-semver.

    An invalid version or range returns False rather than raising.
    """
    try:
        rng = Range(range_str)
    except ValueError:
        return False
    return rng.test(version)


def compare(a, b):
    """Same answer as `semver.compare(a, b)` in node-semver.

    Returns -1, 0 or 1. An invalid version raises ValueError.
    """
    return _parse_version(a).compare(_parse_version(b))
