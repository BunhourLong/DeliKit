"""Semantic versions and npm-style version ranges.

`satisfies(version, range)` and `compare(a, b)` reproduce node-semver's
`semver.satisfies` and `semver.compare` with default options (strict, no
`includePrerelease`): a version is `v`-prefixed `major.minor.patch` with an
optional `-prerelease` and `+build`; a range is `||`-separated comparator
sets of `>`, `>=`, `<`, `<=`, `=`, `~`, `^`, hyphen ranges and `x`-ranges.

An invalid version or range makes `satisfies` return False; `compare`
raises ValueError for an invalid version.
"""

import re

_NUM = r"(?:0|[1-9][0-9]*)"
_XID = r"(?:[0-9]+|[xX*])"
# Numeric identifiers have no leading zeros; a non-numeric identifier
# contains at least one letter or hyphen.
_PRID = r"(?:0|[1-9][0-9]*|[0-9]*[a-zA-Z-][a-zA-Z0-9-]*)"
_BUILDID = r"[0-9A-Za-z-]+"

_CORE = r"({n})\.({n})\.({n})(?:-({p}(?:\.{p})*))?(?:\+({b}(?:\.{b})*))?$".format(
    n=_NUM, p=_PRID, b=_BUILDID
)
_CORE_X = (
    r"({x})(?:\.({x})(?:\.({x})(?:-({p}(?:\.{p})*))?(?:\+({b}(?:\.{b})*))?)?)?$".format(
        x=_XID, p=_PRID, b=_BUILDID
    )
)
_XRE = r"(>=|<=|>|<|=|\^|~)?v?(.*)"

_VER_RE = re.compile(r"^v?" + _CORE)
_XCORE_RE = re.compile(r"^" + _CORE_X)
_OP_RE = re.compile(_XRE)
_HYPHEN_RE = re.compile(r"^(\S+)\s+-\s+(\S+)$")
_OP_SPACE_RE = re.compile(r"(>=|<=|>|<|=)\s+")

ANY = ("any", None)
NONE = ("none", None)


def _ids(text):
    """Prerelease identifiers as comparison keys: numeric first so that a
    purely numeric identifier sorts below any alphanumeric one."""
    out = []
    for part in text.split("."):
        if part.isdigit():
            out.append((0, int(part)))
        else:
            out.append((1, part))
    return tuple(out)


def _parse_version(text):
    """Parse a strict version. Returns (major, minor, patch, prerelease) or
    None. The build metadata is not kept: it is not part of precedence."""
    if not isinstance(text, str):
        return None
    m = _VER_RE.match(text)
    if m is None:
        return None
    pre = _ids(m.group(4)) if m.group(4) else ()
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)), pre)


def _parse_core(text):
    """Parse a possibly partial or wildcarded version for use in a range.
    Returns (major, minor, patch, prerelease) where a missing or wildcard
    component is None, or None when the text is not a valid version core.
    A prerelease or build is only meaningful on a full core; with a wildcard
    it is dropped, as node-semver does."""
    if not isinstance(text, str):
        return None
    m = _XCORE_RE.match(text)
    if m is None:
        return None
    parts = []
    for g in (m.group(1), m.group(2), m.group(3)):
        if g is None or g in "xX*":
            parts.append(None)
        else:
            parts.append(int(g))
    major, minor, patch = parts
    pre = ()
    if None not in parts and m.group(4):
        pre = _ids(m.group(4))
    return (major, minor, patch, pre)


def _xrange(major, minor, patch, pre):
    """A bare (or `=`) x-range as its two boundary comparators."""
    if major is None:
        return [ANY]
    if minor is None:
        return [(">=", (major, 0, 0, ())), ("<", (major + 1, 0, 0, ()))]
    if patch is None:
        return [(">=", (major, minor, 0, ())), ("<", (major, minor + 1, 0, ()))]
    return [("=", (major, minor, patch, pre))]


def _comparator(token):
    """Desugar one comparator into a list of (op, version) comparators, or
    None when the token is not a valid comparator."""
    m = _OP_RE.match(token)
    if m is None:
        return None
    op = m.group(1) or ""
    core = _parse_core(m.group(2))
    if core is None:
        return None
    major, minor, patch, pre = core

    if op in ("", "="):
        return _xrange(major, minor, patch, pre)
    if op == "~":
        if major is None:
            return [ANY]
        if minor is None:
            return [(">=", (major, 0, 0, ())), ("<", (major + 1, 0, 0, ()))]
        if patch is None:
            return [(">=", (major, minor, 0, ())), ("<", (major, minor + 1, 0, ()))]
        return [(">=", (major, minor, patch, pre)), ("<", (major, minor + 1, 0, ()))]
    if op == "^":
        if major is None:
            return [ANY]
        if major > 0 or minor is None:
            upper = (major + 1, 0, 0, ())
        elif minor > 0 or patch is None:
            upper = (0, minor + 1, 0, ())
        else:
            upper = (0, 0, patch + 1, ())
        lower = (major, 0, 0, ()) if minor is None else (major, minor, 0, ())
        if minor is not None and patch is not None:
            lower = (major, minor, patch, pre)
        return [(">=", lower), ("<", upper)]
    # op is >, >=, < or <=
    if major is None:
        # Nothing is greater or smaller than every version.
        return [NONE] if op in (">", "<") else [ANY]
    if minor is None:
        lower = (major + 1, 0, 0, ()) if op in (">", "<=") else (major, 0, 0, ())
        return [(">=" if op in (">", ">=") else "<", lower)]
    if patch is None:
        lower = (major, minor + 1, 0, ()) if op in (">", "<=") else (major, minor, 0, ())
        return [(">=" if op in (">", ">=") else "<", lower)]
    return [(op, (major, minor, patch, pre))]


def _comparator_set(text):
    """Parse one `||`-separated side into a list of comparators."""
    if not text.strip():
        return [ANY]
    m = _HYPHEN_RE.match(text.strip())
    if m is not None:
        left = _parse_core(m.group(1))
        right = _parse_core(m.group(2))
        if left is None or right is None:
            return None
        lmaj, lmin, lpat, lpre = left
        rmaj, rmin, rpat, rpre = right
        if lmaj is None or rmaj is None:
            return None
        if lpat is None:
            low = (lmaj, 0, 0, ()) if lmin is None else (lmaj, lmin, 0, ())
        else:
            low = (lmaj, lmin, lpat, lpre)
        if rpat is None:
            high = ("<", (rmaj + 1, 0, 0, ()) if rmin is None else (rmaj, rmin + 1, 0, ()))
        else:
            high = ("<=", (rmaj, rmin, rpat, rpre))
        return [(">=", low), high]
    glued = _OP_SPACE_RE.sub(r"\1", text)
    comparators = []
    for token in glued.split():
        parsed = _comparator(token)
        if parsed is None:
            return None
        comparators.extend(parsed)
    return comparators


def _parse_range(text):
    """Parse a range into OR-groups of comparators, or None if invalid."""
    if not isinstance(text, str):
        return None
    groups = []
    for side in text.split("||"):
        parsed = _comparator_set(side)
        if parsed is None:
            return None
        groups.append(parsed)
    return groups


def _compare_versions(a, b):
    if a[:3] != b[:3]:
        return -1 if a[:3] < b[:3] else 1
    apre, bpre = a[3], b[3]
    if apre == bpre:
        return 0
    if not apre:
        return 1
    if not bpre:
        return -1
    for x, y in zip(apre, bpre):
        if x != y:
            return -1 if x < y else 1
    return (len(apre) > len(bpre)) - (len(apre) < len(bpre))


def _matches(op, version, target):
    if op == "any":
        return True
    if op == "none":
        return False
    c = _compare_versions(version, target)
    if op == "=":
        return c == 0
    if op == "<":
        return c < 0
    if op == "<=":
        return c <= 0
    if op == ">":
        return c > 0
    return c >= 0


def satisfies(version, range):
    """True when `version` satisfies the npm `range`."""
    parsed = _parse_version(version)
    if parsed is None:
        return False
    groups = _parse_range(range)
    if groups is None:
        return False
    for comparators in groups:
        if not all(_matches(op, parsed, target) for op, target in comparators):
            continue
        # A prerelease version only satisfies a comparator set that mentions
        # a prerelease on the same major.minor.patch.
        if parsed[3]:
            gated = any(
                op not in ("any", "none")
                and target[3]
                and target[:3] == parsed[:3]
                for op, target in comparators
            )
            if not gated:
                continue
        return True
    return False


def compare(a, b):
    """Compare two versions: -1, 0 or 1, as node-semver's `compare` does.
    Raises ValueError when either version is invalid."""
    va = _parse_version(a)
    vb = _parse_version(b)
    if va is None or vb is None:
        raise ValueError("invalid version")
    return _compare_versions(va, vb)
