"""Minimal node-semver-7.x-compatible version and range logic (strict mode).

Only what this project needs:

* ``compare(a, b)`` — mirrors ``semver.compare``.  Invalid versions raise
  ``ValueError``.
* ``satisfies(version, range)`` — mirrors ``semver.satisfies`` with the
  default options (no ``loose``, no ``includePrerelease``).  An invalid
  version or an invalid range yields ``False``; it never raises.

Python standard library only.
"""

import re

__all__ = ["compare", "satisfies"]

# The limits node-semver applies.
_MAX_LENGTH = 256  # maximum length of a version string (after trimming)
_MAX_SAFE_INTEGER = 9007199254740991  # JS Number.MAX_SAFE_INTEGER

_NUMERIC = r"(?:0|[1-9][0-9]*)"
# A prerelease identifier: purely numeric ones may not have leading zeros;
# anything containing a letter or a hyphen is free-form over [0-9A-Za-z-].
_PRERELEASE_ID = r"(?:0|[1-9][0-9]*|[0-9A-Za-z-]*[A-Za-z-][0-9A-Za-z-]*)"
# Build identifiers allow leading zeros everywhere.
_BUILD_ID = r"[0-9A-Za-z-]+"
# One component of a possibly-partial range version: a number or x/X/*.
_XR = r"(?:0|[1-9][0-9]*|[xX*])"

# A full version: optional single lowercase `v`, M.m.p with no leading zeros,
# optional prerelease and optional build.  Anchored with fullmatch.
_VERSION_RE = re.compile(
    r"v?"
    r"(?P<maj>%(num)s)\.(?P<min>%(num)s)\.(?P<pat>%(num)s)"
    r"(?:-(?P<pre>%(pre)s(?:\.%(pre)s)*))?"
    r"(?:\+(?P<bld>%(bld)s(?:\.%(bld)s)*))?"
    % {"num": _NUMERIC, "pre": _PRERELEASE_ID, "bld": _BUILD_ID},
    re.ASCII,
)

# A range version may be partial (missing minor/patch, or x/X/*), but a
# prerelease/build is only allowed on a full M.m.p (nested under patch).
_PARTIAL_BODY = (
    r"(?P<maj>%(xr)s)"
    r"(?:\.(?P<min>%(xr)s)"
    r"(?:\.(?P<pat>%(xr)s)"
    r"(?:-(?P<pre>%(pre)s(?:\.%(pre)s)*))?"
    r"(?:\+(?P<bld>%(bld)s(?:\.%(bld)s)*))?"
    r")?)?"
    % {"xr": _XR, "pre": _PRERELEASE_ID, "bld": _BUILD_ID}
)
# Like node's XRANGEPLAIN, a stray `=`/`v` prefix is tolerated here.
_PARTIAL_RE = re.compile(r"[v=]*" + _PARTIAL_BODY, re.ASCII)
# Node's strict COMPARATOR regex admits only FULLPLAIN (`v?` + full version,
# no `=`) after an operator; the XRANGEPLAIN `[v=\s]*` leniency applies only
# while the operand is still an x-range/partial.
_STRICT_OPERAND_RE = re.compile(r"v?" + _PARTIAL_BODY, re.ASCII)

# Merge operator-with-space prefixes: `>= 1.2.3` -> `>=1.2.3`.  Like node's
# COMPARATORTRIM, the whitespace *before* the operator is kept, so
# `1.2.3 < 2.0.0` stays two separate comparators.
_OP_SPACE_RE = re.compile(r"(\s*)(>=|<=|<|>|=|\^|~>|~)\s+")
# Hyphen range: spaces are required around the hyphen, operands have none.
_HYPHEN_RE = re.compile(r"(\S+)\s+-\s+(\S+)")
# A prerelease identifier that is purely numeric (already validated).
_NUMERIC_ID_RE = re.compile(r"[0-9]+")


class _Version:
    """A parsed version.  Build metadata is parsed but never kept: it has no
    effect on any semver semantics."""

    __slots__ = ("major", "minor", "patch", "prerelease")

    def __init__(self, major, minor, patch, prerelease=()):
        self.major = major
        self.minor = minor
        self.patch = patch
        self.prerelease = prerelease  # tuple of identifiers; () means release


class _Comparator:
    """One comparator: an operator plus a lower/upper bound version.

    ``version is None`` is the ANY (`*`) comparator: it matches everything and
    never enables prereleases in the gate (see ``_test_set``).
    """

    __slots__ = ("op", "version")

    def __init__(self, op, version):
        self.op = op
        self.version = version

    def matches(self, version):
        if self.version is None:
            return True
        result = _cmp_versions(version, self.version)
        if self.op == ">":
            return result > 0
        if self.op == ">=":
            return result >= 0
        if self.op == "<":
            return result < 0
        if self.op == "<=":
            return result <= 0
        return result == 0  # "" / "="


_ANY = _Comparator(None, None)
_NEGATIVE_ZERO = ("0",)  # the `-0` in `<2.0.0-0` style upper bounds


def _cmp_prerelease(a, b):
    if not a and not b:
        return 0
    if not a:  # a release outranks any prerelease
        return 1
    if not b:
        return -1
    for x, y in zip(a, b):
        if x == y:
            continue
        x_num = _NUMERIC_ID_RE.fullmatch(x) is not None
        y_num = _NUMERIC_ID_RE.fullmatch(y) is not None
        if x_num and y_num:  # numeric identifiers compare numerically
            return -1 if int(x) < int(y) else 1
        if x_num:  # numeric < alphanumeric
            return -1
        if y_num:
            return 1
        return -1 if x < y else 1  # ASCII, case-sensitive
    if len(a) != len(b):  # a shorter strict-prefix list loses
        return -1 if len(a) < len(b) else 1
    return 0


def _cmp_versions(a, b):
    for field in ("major", "minor", "patch"):
        x, y = getattr(a, field), getattr(b, field)
        if x != y:
            return -1 if x < y else 1
    return _cmp_prerelease(a.prerelease, b.prerelease)


def _parse_version(value):
    """Strictly parse a full version.  Raises ValueError when invalid."""
    if not isinstance(value, str):
        raise ValueError("version must be a string")
    if len(value) > _MAX_LENGTH:  # node checks the raw string before trimming
        raise ValueError("version longer than %d characters" % _MAX_LENGTH)
    text = value.strip()  # JS-trim-like: strips surrounding whitespace incl. \t\n
    if not text:
        raise ValueError("empty version")
    match = _VERSION_RE.fullmatch(text)
    if not match:
        raise ValueError("invalid version: %r" % value)
    major, minor, patch = (int(match.group(g)) for g in ("maj", "min", "pat"))
    if max(major, minor, patch) > _MAX_SAFE_INTEGER:
        raise ValueError("version component above MAX_SAFE_INTEGER: %r" % value)
    prerelease = tuple(match.group("pre").split(".")) if match.group("pre") else ()
    return _Version(major, minor, patch, prerelease)


def _parse_partial(text):
    """Parse a version-or-partial (x-range) operand from a range.

    Returns ``(major, minor, patch, prerelease)`` where major/minor/patch are
    ``None`` when missing or wildcard.  Raises ValueError when invalid.
    """
    match = _PARTIAL_RE.fullmatch(text)
    if not match:
        raise ValueError("invalid version or partial: %r" % text)

    def component(name):
        raw = match.group(name)
        if raw is None or raw in ("x", "X", "*"):
            return None
        number = int(raw)  # safe: the regex guarantees ASCII digits, no leading zeros
        if number > _MAX_SAFE_INTEGER:
            raise ValueError("range component above MAX_SAFE_INTEGER: %r" % raw)
        return number

    prerelease = tuple(match.group("pre").split(".")) if match.group("pre") else ()
    return component("maj"), component("min"), component("pat"), prerelease


def _bump(component):
    """Increment one component for a computed bound (major+1, minor+1,
    patch+1).  Node re-parses expanded bounds through the strict SemVer
    parser, so a bound above MAX_SAFE_INTEGER invalidates the range."""
    if component + 1 > _MAX_SAFE_INTEGER:
        raise ValueError("computed bound above MAX_SAFE_INTEGER")
    return component + 1


def _caret_high(major, minor, patch):
    """Exclusive upper bound of a caret range; ``patch`` may be None."""
    if major > 0:
        return _Version(_bump(major), 0, 0, _NEGATIVE_ZERO)
    if minor > 0:
        return _Version(0, _bump(minor), 0, _NEGATIVE_ZERO)
    if patch is None:  # ^0.0.x behaves like ^0.0 -> bump the minor
        return _Version(0, 1, 0, _NEGATIVE_ZERO)
    return _Version(0, 0, _bump(patch), _NEGATIVE_ZERO)


def _comparators_for(op, parts):
    """Build the comparator list for one `op partial` comparator."""
    major, minor, patch, prerelease = parts

    if major is None:  # `*`, `x`, `>=x`, `<=x`, `=x` match anything
        if op in (">", "<"):  # `>x` / `<x` match nothing
            return [_Comparator("<", _Version(0, 0, 0, _NEGATIVE_ZERO))]
        return [_ANY]

    if minor is None:  # `1`, `1.x`, `~1`, `^1`, `>=1`, ...
        if op in ("", "=", "~", "^"):
            return [
                _Comparator(">=", _Version(major, 0, 0)),
                _Comparator("<", _Version(_bump(major), 0, 0, _NEGATIVE_ZERO)),
            ]
        if op == ">=":
            return [_Comparator(">=", _Version(major, 0, 0))]
        if op == ">":  # >1 -> >=2.0.0
            return [_Comparator(">=", _Version(_bump(major), 0, 0))]
        if op == "<":  # <1 -> <1.0.0-0
            return [_Comparator("<", _Version(major, 0, 0, _NEGATIVE_ZERO))]
        # "<="  # <=1 -> <2.0.0-0
        return [_Comparator("<", _Version(_bump(major), 0, 0, _NEGATIVE_ZERO))]

    if patch is None:  # `1.2`, `1.2.x`, `~1.2`, `^1.2`, `>=1.2`, ...
        if op in ("", "=", "~"):
            return [
                _Comparator(">=", _Version(major, minor, 0)),
                _Comparator("<", _Version(major, _bump(minor), 0, _NEGATIVE_ZERO)),
            ]
        if op == "^":
            return [
                _Comparator(">=", _Version(major, minor, 0)),
                _Comparator("<", _caret_high(major, minor, None)),
            ]
        if op == ">=":
            return [_Comparator(">=", _Version(major, minor, 0))]
        if op == ">":  # >1.2 -> >=1.3.0
            return [_Comparator(">=", _Version(major, _bump(minor), 0))]
        if op == "<":  # <1.2 -> <1.2.0-0
            return [_Comparator("<", _Version(major, minor, 0, _NEGATIVE_ZERO))]
        # "<="  # <=1.2 -> <1.3.0-0
        return [_Comparator("<", _Version(major, _bump(minor), 0, _NEGATIVE_ZERO))]

    full = _Version(major, minor, patch, prerelease)
    if op in ("", "=", ">", ">=", "<", "<="):
        return [_Comparator("=" if op == "" else op, full)]
    if op == "~":  # ~1.2.3 -> >=1.2.3 <1.3.0-0
        return [_Comparator(">=", full), _Comparator("<", _Version(major, _bump(minor), 0, _NEGATIVE_ZERO))]
    # "^"  # ^1.2.3 -> >=1.2.3 <2.0.0-0 (prerelease kept on the lower bound)
    return [_Comparator(">=", full), _Comparator("<", _caret_high(major, minor, patch))]


def _validated_operand(text):
    """Validate a comparator operand the way node does for the operator and
    bare-version paths: when the operand is a FULL version it is re-parsed
    through the strict COMPARATOR grammar (`v?` + version, no `=` anywhere);
    the lenient `[v=]*` prefix is only tolerated for partial/x-range
    operands, which node routes through XRANGEPLAIN instead."""
    if _STRICT_OPERAND_RE.fullmatch(text):
        return _parse_partial(text)
    parts = _parse_partial(text)  # lenient parse, tolerated for x-ranges
    major, minor, patch, _pre = parts
    if major is not None and minor is not None and patch is not None:
        raise ValueError("invalid comparator operand: %r" % text)
    return parts


def _parse_comparator(token):
    """Parse one whitespace-free comparator token.  Raises ValueError."""
    op = ""
    body = token
    for candidate in (">=", "<=", ">", "<", "=", "~>", "~", "^"):
        if token.startswith(candidate):
            op = candidate
            body = token[len(candidate):]
            break
    if not body:
        raise ValueError("comparator without a version: %r" % token)
    if op == "~>":  # node accepts `~>` as a tilde alias in strict mode
        op = "~"
    if op in ("", ">", ">=", "<", "<=", "="):
        parts = _validated_operand(body)
    else:  # tilde/caret keep node's lenient XRANGEPLAIN operand handling
        parts = _parse_partial(body)
    return _comparators_for(op, parts)


def _hyphen_comparators(lower, upper):
    """`A - B` -> `>=A <=B`, with partial ends filled per node-semver."""
    comparators = []
    low_major, low_minor, low_patch, low_pre = lower
    if low_major is not None:
        if low_minor is None:  # 1 - ... -> >=1.0.0
            comparators.append(_Comparator(">=", _Version(low_major, 0, 0)))
        elif low_patch is None:  # 1.2 - ... -> >=1.2.0
            comparators.append(_Comparator(">=", _Version(low_major, low_minor, 0)))
        else:
            comparators.append(_Comparator(">=", _Version(low_major, low_minor, low_patch, low_pre)))
    high_major, high_minor, high_patch, high_pre = upper
    if high_major is not None:
        if high_minor is None:  # ... - 2 -> <3.0.0-0
            comparators.append(_Comparator("<", _Version(_bump(high_major), 0, 0, _NEGATIVE_ZERO)))
        elif high_patch is None:  # ... - 2.3 -> <2.4.0-0
            comparators.append(_Comparator("<", _Version(high_major, _bump(high_minor), 0, _NEGATIVE_ZERO)))
        else:
            comparators.append(_Comparator("<=", _Version(high_major, high_minor, high_patch, high_pre)))
    return comparators


def _is_any_comparator(comparator):
    """node: a comparator is ANY when it is `*`/`x`/an empty branch, or one
    that normalizes to ANY (replaceGTE0 turns `>=0.0.0` into `*`)."""
    if comparator.version is None:
        return True
    return (
        comparator.op == ">="
        and comparator.version.major == 0
        and comparator.version.minor == 0
        and comparator.version.patch == 0
        and not comparator.version.prerelease
    )


def _parse_range(range):
    """Parse a range into OR-groups (comparator sets).  Raises ValueError."""
    if not isinstance(range, str):
        raise ValueError("range must be a string")
    trimmed = range.strip()
    if not trimmed:  # "" or whitespace-only -> `*`
        return [[_ANY]]
    merged = _OP_SPACE_RE.sub(r"\1\2", trimmed)
    sets = []
    for branch in merged.split("||"):
        branch = branch.strip()
        if not branch:  # an empty `||` branch is `*`
            sets.append([_ANY])
            continue
        hyphen = _HYPHEN_RE.fullmatch(branch)
        if hyphen:
            lower = _validated_operand(hyphen.group(1))
            upper = _validated_operand(hyphen.group(2))
            sets.append(_hyphen_comparators(lower, upper))
            continue
        comparators = []
        for token in branch.split():  # AND: split on whitespace runs
            comparators.extend(_parse_comparator(token))
        sets.append(comparators)
    # node: "if we have any that are *, then the range is just *" — a branch
    # consisting of a lone ANY comparator collapses the WHOLE range.
    if any(len(comparators) == 1 and _is_any_comparator(comparators[0]) for comparators in sets):
        return [[_ANY]]
    return sets


def _test_set(version, comparators):
    """A comparator set (AND) against one version, with the default-options
    prerelease gate: a prerelease version needs a comparator whose own bound
    carries a prerelease and the same (major, minor, patch) tuple."""
    for comparator in comparators:
        if not comparator.matches(version):
            return False
    if version.prerelease:
        for comparator in comparators:
            bound = comparator.version
            if bound is None or not bound.prerelease:
                continue
            if bound.major == version.major and bound.minor == version.minor and bound.patch == version.patch:
                return True
        return False
    return True


def satisfies(version, range):
    """True when `version` is inside `range`, node-semver default options.

    Invalid versions and invalid ranges (including one invalid `||` branch,
    which poisons the whole range) give False.  Never raises.
    """
    try:
        parsed = _parse_version(version)
        sets = _parse_range(range)
    except ValueError:
        return False
    return any(_test_set(parsed, comparators) for comparators in sets)


def compare(a, b):
    """node-semver's `semver.compare`: -1, 0 or 1.  Build metadata is ignored.

    Raises ValueError when either argument is not a valid version.
    """
    return _cmp_versions(_parse_version(a), _parse_version(b))
