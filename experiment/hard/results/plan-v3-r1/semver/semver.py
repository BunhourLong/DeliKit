"""node-semver compatible version comparison and range testing.

Implements ``satisfies(version, range)`` and ``compare(a, b)`` with the same
semantics as the npm ``semver`` package (https://github.com/npm/node-semver)
with its default options (``loose`` off, ``includePrerelease`` off).

Python standard library only.  ASCII digits are required everywhere (the
``re.ASCII`` flag / explicit ``[0-9]`` classes keep Unicode digits out, since
``re``'s ``\\d`` is Unicode-aware and ``int()`` accepts far too much).
"""

import re

MAX_LENGTH = 256
MAX_SAFE_INTEGER = (1 << 53) - 1

# ---------------------------------------------------------------------------
# Version grammar (strict)
# ---------------------------------------------------------------------------

_NUMERIC_ID = r"(?:0|[1-9][0-9]*)"
_NON_NUMERIC_ID = r"[0-9]*[A-Za-z-][0-9A-Za-z-]*"
_PRERELEASE_ID = r"(?:" + _NUMERIC_ID + "|" + _NON_NUMERIC_ID + r")"
_PRERELEASE = _PRERELEASE_ID + r"(?:\." + _PRERELEASE_ID + r")*"
_BUILD_ID = r"[0-9A-Za-z-]+"
_BUILD = _BUILD_ID + r"(?:\." + _BUILD_ID + r")*"
_CORE_NUM = r"(0|[1-9][0-9]*)"

# Optional single leading lowercase "v" only: "V1.2.3" and "=1.2.3" are not
# versions.  Core numbers have no leading zeros and must fit in a JS double.
_VERSION_RE = re.compile(
    r"v?"
    + _CORE_NUM + r"\." + _CORE_NUM + r"\." + _CORE_NUM
    + r"(?:-(" + _PRERELEASE + r"))?"
    + r"(?:\+(" + _BUILD + r"))?$",
    re.ASCII,
)

_NUMERIC_ONLY_RE = re.compile(_NUMERIC_ID + r"$", re.ASCII)


class Version(object):
    """A parsed version.  Build metadata is discarded on parse."""

    __slots__ = ("major", "minor", "patch", "prerelease")

    def __init__(self, major, minor, patch, prerelease=()):
        self.major = major
        self.minor = minor
        self.patch = patch
        # tuple of ints (numeric ids) and strs (alphanumeric ids)
        self.prerelease = tuple(prerelease)

    def __eq__(self, other):
        if not isinstance(other, Version):
            return NotImplemented
        return (self.major == other.major and self.minor == other.minor
                and self.patch == other.patch
                and self.prerelease == other.prerelease)

    def __ne__(self, other):
        result = self.__eq__(other)
        return result if result is NotImplemented else not result

    def __hash__(self):
        return hash((self.major, self.minor, self.patch, self.prerelease))


def _parse_prerelease(text):
    ids = []
    for part in text.split("."):
        if _NUMERIC_ONLY_RE.match(part):
            ids.append(int(part))
        else:
            ids.append(part)
    return tuple(ids)


def _parse_version(s):
    """Return a Version, or None when *s* is not a valid strict version."""
    if len(s) > MAX_LENGTH:  # checked on the raw string, as node-semver does
        return None
    m = _VERSION_RE.match(s.strip())
    if not m:
        return None
    major = int(m.group(1))
    minor = int(m.group(2))
    patch = int(m.group(3))
    if major > MAX_SAFE_INTEGER or minor > MAX_SAFE_INTEGER \
            or patch > MAX_SAFE_INTEGER:
        return None
    prerelease = _parse_prerelease(m.group(4)) if m.group(4) else ()
    return Version(major, minor, patch, prerelease)


def _pr_key(identifier):
    # numeric identifiers sort before alphanumeric ones (R13/R14: plain int
    # comparison of numeric ids, no float emulation)
    if isinstance(identifier, int):
        return (0, identifier, "")
    return (1, 0, identifier)


def _cmp_prerelease(a, b):
    if not a and not b:
        return 0
    if not a:
        return 1  # release > prerelease
    if not b:
        return -1
    for x, y in zip(a, b):
        kx, ky = _pr_key(x), _pr_key(y)
        if kx != ky:
            return -1 if kx < ky else 1
    if len(a) == len(b):
        return 0
    return -1 if len(a) < len(b) else 1  # longer id list wins


def _cmp_version(a, b):
    for x, y in ((a.major, b.major), (a.minor, b.minor), (a.patch, b.patch)):
        if x != y:
            return -1 if x < y else 1
    return _cmp_prerelease(a.prerelease, b.prerelease)


def compare(a, b):
    """Compare two version strings: -1, 0 or 1, as node-semver's compare().

    Raises ValueError on an invalid version.
    """
    va = _parse_version(a)
    if va is None:
        raise ValueError("Invalid version: %r" % (a,))
    vb = _parse_version(b)
    if vb is None:
        raise ValueError("Invalid version: %r" % (b,))
    return _cmp_version(va, vb)


# ---------------------------------------------------------------------------
# Range grammar
# ---------------------------------------------------------------------------

# Comparator sentinel: version None means the ANY comparator ("*").
ANY_OP = ""

# x-range "version" used for hyphen bounds / comparator tokens: each part is
# digits, x, X or * (or absent).  node-semver's XRANGEPLAIN tolerates a
# "[v=\s]*" prefix (any mix of "v", "=" and whitespace) before the version.
_XR_NUM = r"(?:0|[1-9][0-9]*|[xX*])"
_XR_PREFIX = r"[v=\s]*"
_XR_PARTS = (
    _XR_PREFIX
    + r"(?P<M>" + _XR_NUM + r")"
    + r"(?:\.(?P<m>" + _XR_NUM + r")"
    + r"(?:\.(?P<p>" + _XR_NUM + r")"
    + r"(?:-(?P<pre>" + _PRERELEASE + r"))?"
    + r"(?:\+(?P<b>" + _BUILD + r"))?"
    + r")?)?"
)
_XR_PARTS_RE = re.compile(_XR_PARTS + r"$")

# group-free variant, for matching bound substrings inside the hyphen regex
_XR_PARTS_FLAT = _XR_PARTS.replace("?P<M>", "?:").replace("?P<m>", "?:") \
    .replace("?P<p>", "?:").replace("?P<pre>", "?:").replace("?P<b>", "?:")

_HYPHEN_FULL_RE = re.compile(
    r"\s*(?P<lo>" + _XR_PARTS_FLAT + r")\s+-\s+(?P<hi>"
    + _XR_PARTS_FLAT + r")\s*$"
)

# Operators recognised in a comparator set.  "~>" is an alias of "~".
_OP_RE = re.compile(r"~>|~|\^|>=|<=|>|<|=")
# Version token after an operator or at a bare position: node's XRANGEPLAIN
# "[v=\s]*" prefix, minus whitespace (whitespace separates tokens in node's
# pipeline, so it can never occur inside a token), then a version-ish body
# (digits, x/X/*, dots, prerelease/build chars).
# Bare tokens never start with "=" (it is consumed as the "=" operator).
_VER_TOKEN_RE = re.compile(r"[v=]*(?:[0-9xX*][0-9A-Za-z.*\-+]*)")


def _is_x(part):
    return part is None or part in ("x", "X", "*")


def _xr_number(part):
    """Return int for a numeric part, None for x/X/* or absent."""
    if part is None or part in ("x", "X", "*"):
        return None
    n = int(part)
    if n > MAX_SAFE_INTEGER:
        return False
    return n


def _xr_parts(text):
    m = _XR_PARTS_RE.match(text)
    if not m:
        return None
    M = _xr_number(m.group("M"))
    if M is False:
        return None
    mm = _xr_number(m.group("m"))
    if mm is False:
        return None
    p = _xr_number(m.group("p"))
    if p is False:
        return None
    pre = m.group("pre")
    return (M, mm, p, pre)


def _v(M, m, p, pre=None):
    return Version(M, m, p, _parse_prerelease(pre) if pre else ())


_ZERO_RELEASE = Version(0, 0, 0)
_PRERELEASE_ZERO = Version(0, 0, 0, (0,))


def _gte0_to_any(comparators):
    # node-semver collapses a bare ">=0.0.0" comparator to ANY
    out = []
    for op, ver in comparators:
        if op == ">=" and ver == _ZERO_RELEASE:
            out.append((ANY_OP, None))
        else:
            out.append((op, ver))
    return out


def _hyphen_comparators(lo, hi):
    """node-semver's hyphenReplace, on parsed x-range parts."""
    comparators = []
    lM, lm, lp, lpre = lo
    if lM is None:
        pass  # "* - x" has no lower bound
    elif lm is None:
        comparators.append((">=", _v(lM, 0, 0)))
    elif lp is None:
        comparators.append((">=", _v(lM, lm, 0)))
    else:
        comparators.append((">=", _v(lM, lm, lp, lpre)))

    hM, hm, hp, hpre = hi
    if hM is None:
        pass  # upper end may be "*"
    elif hm is None:
        comparators.append(("<", _v(hM + 1, 0, 0, "0")))
    elif hp is None:
        comparators.append(("<", _v(hM, hm + 1, 0, "0")))
    elif hpre:
        comparators.append(("<=", _v(hM, hm, hp, hpre)))
    else:
        comparators.append(("<=", _v(hM, hm, hp)))
    return comparators


def _expand_token(op, ver):
    """Expand one comparator token into a list of (op, Version) comparators.

    Returns None when the token is not a valid comparator.  Caret/tilde
    tokens keep node's tolerant XRANGEPLAIN prefix; plain comparators fold
    at most one "=" into the operator and allow a single "v" before the
    digits, so a fully specified version on a plain comparator may carry
    only "" or "v" as its prefix (partial versions desugar through the
    x-range path and keep the tolerant prefix).
    """
    parts = _xr_parts(ver)
    if parts is None:
        return None
    M, m, p, pre = parts
    if op == "~>":
        op = "~"
    if op not in ("~", "^"):
        # node's COMPARATOR is "(operator)?=? + v? + full triple": a plain
        # comparator whose version token begins with "=" or more than one
        # "v" ("==1.2.3", "vv1.2.3", ">=v=1.2.3") is invalid, while a
        # partial/x-range version ("==1.2.x", ">= =1.2") keeps the
        # tolerant XRANGEPLAIN prefix.
        if _VERSION_RE.match(ver) is None \
                and M is not None and m is not None and p is not None:
            return None

    if op == "~":
        # ~1.2.3 -> >=1.2.3 <1.3.0-0 ; ~1.2 -> >=1.2.0 <1.3.0-0 ; ~1 -> ...
        if M is None:
            return [(ANY_OP, None)]
        if m is None:
            return [(">=", _v(M, 0, 0)), ("<", _v(M + 1, 0, 0, "0"))]
        if p is None:
            return [(">=", _v(M, m, 0)), ("<", _v(M, m + 1, 0, "0"))]
        # tilde never pins the patch level, even for 0.0.x:
        # ~0.0.1 -> >=0.0.1 <0.1.0-0
        return [(">=", _v(M, m, p, pre)), ("<", _v(M, m + 1, 0, "0"))]

    if op == "^":
        # ^1.2.3 -> >=1.2.3 <2.0.0-0 ; ^0.2.3 -> >=0.2.3 <0.3.0-0 ;
        # ^0.0.3 -> >=0.0.3 <0.0.4-0 ; ^0.0[x] -> >=0.0.0 <0.1.0-0 ...
        if M is None:
            return [(ANY_OP, None)]
        if m is None:
            return [(">=", _v(M, 0, 0)), ("<", _v(M + 1, 0, 0, "0"))]
        if p is None:
            if M == 0:
                return [(">=", _v(0, m, 0)), ("<", _v(0, m + 1, 0, "0"))]
            return [(">=", _v(M, m, 0)), ("<", _v(M + 1, 0, 0, "0"))]
        lower = (">=", _v(M, m, p, pre))
        if M == 0 and m == 0:
            upper = ("<", _v(0, 0, p + 1, "0"))
        elif M == 0:
            upper = ("<", _v(0, m + 1, 0, "0"))
        else:
            upper = ("<", _v(M + 1, 0, 0, "0"))
        return [lower, upper]

    # plain comparators / bare x-ranges
    if M is None:
        if op in (">", "<"):
            return [("<", _PRERELEASE_ZERO)]  # >* and <* satisfy nothing
        return [(ANY_OP, None)]
    if m is None:
        if op == ">":
            return [(">=", _v(M + 1, 0, 0))]
        if op == "<":
            return [("<", _v(M, 0, 0, "0"))]
        if op == "<=":
            return [("<", _v(M + 1, 0, 0, "0"))]
        if op == ">=":
            return [(">=", _v(M, 0, 0))]
        return [(">=", _v(M, 0, 0)), ("<", _v(M + 1, 0, 0, "0"))]
    if p is None:
        if op == ">":
            return [(">=", _v(M, m + 1, 0))]
        if op == "<":
            # node's replaceXRange sets pr = '-0' for every "<" + partial /
            # x-range case: <1.2 -> <1.2.0-0, <1.2.x -> <1.2.0-0
            return [("<", _v(M, m, 0, "0"))]
        if op == "<=":
            return [("<", _v(M, m + 1, 0, "0"))]
        if op == ">=":
            return [(">=", _v(M, m, 0))]
        return [(">=", _v(M, m, 0)), ("<", _v(M, m + 1, 0, "0"))]
    version = _v(M, m, p, pre)
    if op in ("", "="):
        return [("=", version)]
    return [(op, version)]


def _tokenize(alternative):
    """Split an alternative into (operator, version-token) pairs.

    Mirrors node's parseRange pipeline.  Comparators are whitespace-
    separated: a version token must be followed by whitespace or the end of
    the alternative ("">=1.2.3<2.0.0" is one invalid token, not two).
    COMPARATORTRIM removes whitespace between an operator and its version,
    and merges "<"/">" followed by whitespace and "=" into "<="/">=" (as
    long as the "=" is followed immediately by the version, since any other
    whitespace would split the token in node: "> = 1.2.3" is invalid).
    TILDETRIM equivalently merges "~"/"~>" followed by whitespace and ">"
    into "~>" ("~ >1.2.3" is "~>1.2.3").  A version token may carry node's
    XRANGEPLAIN "[v=\s]*" prefix minus whitespace ("~=1.2.3", "^ =1.2.3").
    Any leftover garbage invalidates the alternative (returns None).
    """
    tokens = []
    i, n = 0, len(alternative)
    while i < n:
        if alternative[i].isspace():
            i += 1
            continue
        mop = _OP_RE.match(alternative, i)
        if mop:
            op = mop.group()
            i = mop.end()
            ws = False
            while i < n and alternative[i].isspace():
                ws = True
                i += 1
            if ws and op in ("~", "~>") and i < n and alternative[i] == ">":
                # TILDETRIM: "~ >..." / "~> >..." become "~>..."
                op = "~>"
                i += 1
                if i < n and alternative[i].isspace():
                    return None
            elif ws and op in (">", "<") and i < n \
                    and alternative[i] == "=":
                # COMPARATORTRIM: "> =1.2.3" becomes ">=1.2.3"
                op += "="
                i += 1
                if i < n and alternative[i].isspace():
                    return None
        else:
            op = ""
        mver = _VER_TOKEN_RE.match(alternative, i)
        if not mver:
            return None
        tokens.append((op, mver.group()))
        i = mver.end()
        # a version token must be followed by whitespace or the end
        if i < n and not alternative[i].isspace():
            return None
    return tokens


def _parse_comparator_set(alternative):
    """Parse one "||" alternative into a list of comparators (or None)."""
    comparators = None
    m = _HYPHEN_FULL_RE.match(alternative)
    if m is not None:
        lo = _xr_parts(m.group("lo"))
        hi = _xr_parts(m.group("hi"))
        if lo is not None and hi is not None:
            comparators = _hyphen_comparators(lo, hi)
    if comparators is None:
        tokens = _tokenize(alternative)
        if tokens is None:
            return None
        comparators = []
        for op, ver in tokens:
            expanded = _expand_token(op, ver)
            if expanded is None:
                return None
            comparators.extend(expanded)
    return _gte0_to_any(comparators)


def parse_range(range_str):
    """Parse a range into a list of comparator sets (or None if invalid).

    An empty range or empty alternative is ANY.  node's MAX_LENGTH guards
    version strings only, so no length cap is applied to ranges.
    """
    range_str = range_str.strip()
    sets = []
    for alternative in re.split(r"\s*\|\|\s*", range_str):
        comparator_set = _parse_comparator_set(alternative)
        if comparator_set is None:
            return None
        sets.append(comparator_set)
    return sets


# ---------------------------------------------------------------------------
# Satisfies
# ---------------------------------------------------------------------------

def _comparator_test(version, op, cv):
    if cv is None:  # ANY comparator matches everything numerically
        return True
    c = _cmp_version(version, cv)
    if op == "=":
        return c == 0
    if op == ">":
        return c > 0
    if op == ">=":
        return c >= 0
    if op == "<":
        return c < 0
    if op == "<=":
        return c <= 0
    return True  # "" (bare) is equality too, but only stored as "="


def _test_set(comparators, version):
    for op, cv in comparators:
        if not _comparator_test(version, op, cv):
            return False
    if version.prerelease:
        # node-semver's testSet: a prerelease version only satisfies a set if
        # some comparator in the set carries a prerelease with the same
        # [major, minor, patch].  ANY comparators never enable prereleases.
        for op, cv in comparators:
            if cv is not None and cv.prerelease:
                if (cv.major == version.major and cv.minor == version.minor
                        and cv.patch == version.patch):
                    return True
        return False
    return True


def satisfies(version, range):
    """node-semver's satisfies() with default options.

    Invalid versions and invalid ranges give False, never an error; only
    the range parse is guarded (node only guards ``new Range(...)``).
    """
    if not version:  # node's Range.test rejects the empty version up front
        return False
    try:
        sets = parse_range(range)
    except Exception:
        return False  # any malformed-range path must degrade to False
    if sets is None:
        return False
    v = _parse_version(version)
    if v is None:
        return False  # invalid (incl. whitespace-only) version: no match
    return any(_test_set(comparator_set, v) for comparator_set in sets)
