"""Node-semver compatible version and range logic.

`satisfies(version, range)` returns the same answer as
`semver.satisfies(version, range)` from https://github.com/npm/node-semver
with its default options (no `loose`, no `includePrerelease`).  An invalid
version or an invalid range yields False, never an error.

`compare(a, b)` returns -1, 0 or 1 like `semver.compare(a, b)`; an invalid
version raises ValueError.

The parsing and range-expansion rules are a faithful port of node-semver
(classes/semver.js, classes/range.js, classes/comparator.js and the regexes
in internal/re.js), so x-ranges, tildes, carets, hyphen ranges, comparator
sets, `||` alternatives and the "prerelease versions only match when the
range names the same [major, minor, patch] tuple" rule all behave exactly
as npm ranges do.
"""

import re

__all__ = ["satisfies", "compare"]

# --- constants (internal/constants.js) -------------------------------------

_MAX_LENGTH = 256
_MAX_SAFE_INTEGER = 9007199254740991

# --- regex fragments (internal/re.js, strict mode) --------------------------

_NUMERIC = r"(?:0|[1-9][0-9]*)"                              # no leading zeros
_NUMERIC_LOOSE = r"(?:[0-9]+)"
_NONNUMERIC = r"(?:[0-9]*[a-zA-Z-][a-zA-Z0-9-]*)"

_PRERELEASE_ID = r"(?:" + _NONNUMERIC + r"|" + _NUMERIC + r")"
_PRERELEASE_ID_LOOSE = r"(?:" + _NONNUMERIC + r"|" + _NUMERIC_LOOSE + r")"

# one capturing group: the whole dot-separated identifier list
_PRERELEASE = r"(?:-(" + _PRERELEASE_ID + r"(?:\." + _PRERELEASE_ID + r")*))"
_PRERELEASE_LOOSE = (
    r"(?:-?(" + _PRERELEASE_ID_LOOSE + r"(?:\." + _PRERELEASE_ID_LOOSE + r")*))"
)

_BUILD_ID = r"[a-zA-Z0-9-]+"
_BUILD = r"(?:\+(" + _BUILD_ID + r"(?:\." + _BUILD_ID + r")*))"

_MAINVERSION = r"(" + _NUMERIC + r")\.(" + _NUMERIC + r")\.(" + _NUMERIC + r")"
_MAINVERSION_LOOSE = (
    r"(" + _NUMERIC_LOOSE + r")\.(" + _NUMERIC_LOOSE + r")\.(" + _NUMERIC_LOOSE + r")"
)

_FULLPLAIN = r"v?" + _MAINVERSION + _PRERELEASE + r"?" + _BUILD + r"?"
_FULL = r"^" + _FULLPLAIN + r"\Z"

_GTLT = r"((?:<|>)?=?)"

_XRANGE_ID = r"(?:" + _NUMERIC + r"|x|X|\*)"

# captures: major, minor, patch, prerelease, build
_XRANGEPLAIN = (
    r"[v=\s]*(" + _XRANGE_ID + r")"
    r"(?:\.(" + _XRANGE_ID + r")"
    r"(?:\.(" + _XRANGE_ID + r")"
    r"(?:" + _PRERELEASE + r")?"
    + _BUILD + r"?)?)?"
)

_XRANGE = r"^" + _GTLT + r"\s*" + _XRANGEPLAIN + r"\Z"
_TILDE = r"^(?:~>?)" + _XRANGEPLAIN + r"\Z"
_CARET = r"^(?:\^)" + _XRANGEPLAIN + r"\Z"

_LOOSEPLAIN = (
    r"[v=\s]*" + _MAINVERSION_LOOSE + _PRERELEASE_LOOSE + r"?" + _BUILD + r"?"
)

# captures: gtlt, then the full version (plus unused inner groups)
_COMPARATOR = r"^" + _GTLT + r"\s*(" + _FULLPLAIN + r")\Z|^$"

# captures: leading space, gtlt, the version-ish text (plus unused inner groups).
# The greedy version-prefix scan is capped (like node's safeRe does) so that
# long junk inputs cannot backtrack quadratically; anything beyond the cap
# fails comparator validation anyway, so results are unchanged.
def _capped(fragment):
    return fragment.replace(r"[v=\s]*", r"[v=\s]{0,256}")


_COMPARATORTRIM = (
    r"(\s*)" + _GTLT + r"\s*(" + _capped(_LOOSEPLAIN) + r"|" + _capped(_XRANGEPLAIN) + r")"
)

# captures: left text + its five parts, right text + its five parts
_HYPHENRANGE = (
    r"^\s*(" + _XRANGEPLAIN + r")\s+-\s+(" + _XRANGEPLAIN + r")\s*\Z"
)

_TILDETRIM = r"(\s*)(?:~>?)\s+"
_CARETTRIM = r"(\s*)(?:\^)\s+"

_STAR = r"(<|>)?=?\s*\*"
_GTE0 = r"^\s*>=\s*0\.0\.0\s*\Z"

_FULL_RE = re.compile(_FULL)
_XRANGE_RE = re.compile(_XRANGE)
_TILDE_RE = re.compile(_TILDE)
_CARET_RE = re.compile(_CARET)
_COMPARATOR_RE = re.compile(_COMPARATOR)
_COMPARATORTRIM_RE = re.compile(_COMPARATORTRIM)
_HYPHENRANGE_RE = re.compile(_HYPHENRANGE)
_TILDETRIM_RE = re.compile(_TILDETRIM)
_CARETTRIM_RE = re.compile(_CARETTRIM)
_STAR_RE = re.compile(_STAR)
_GTE0_RE = re.compile(_GTE0)
_BUILD_RE = re.compile(_BUILD)
_BUILD_G_RE = re.compile(_BUILD)
_NUMERIC_ID_RE = re.compile(r"^[0-9]+$")
_WHITESPACE_G_RE = re.compile(r"\s+")


class SemVerError(ValueError):
    """Raised when a version string is not a valid semver version."""


# --- SemVer (classes/semver.js) ---------------------------------------------


def _compare_identifiers(a, b):
    """Port of internal/identifiers.js compareIdentifiers."""
    if isinstance(a, int) and isinstance(b, int):
        return (a > b) - (a < b)
    anum = isinstance(a, int) or _NUMERIC_ID_RE.match(a) is not None
    bnum = isinstance(b, int) or _NUMERIC_ID_RE.match(b) is not None
    if anum and bnum:
        a = int(a)
        b = int(b)
    if a == b:
        return 0
    if anum and not bnum:
        return -1
    if bnum and not anum:
        return 1
    return -1 if a < b else 1


class SemVer(object):
    __slots__ = ("major", "minor", "patch", "prerelease", "build", "version")

    def __init__(self, version):
        if not isinstance(version, str):
            raise SemVerError(
                "Invalid version. Must be a string. Got type %s" % type(version)
            )
        if len(version) > _MAX_LENGTH:
            raise SemVerError("version is longer than %d characters" % _MAX_LENGTH)

        m = _FULL_RE.match(version.strip())
        if m is None:
            raise SemVerError("Invalid Version: %s" % version)

        self.major = int(m.group(1))
        self.minor = int(m.group(2))
        self.patch = int(m.group(3))
        for part in (self.major, self.minor, self.patch):
            if part > _MAX_SAFE_INTEGER or part < 0:
                raise SemVerError("Invalid version component")

        if m.group(4) is None:
            self.prerelease = []
        else:
            ids = []
            for ident in m.group(4).split("."):
                if _NUMERIC_ID_RE.match(ident):
                    num = int(ident)
                    if 0 <= num < _MAX_SAFE_INTEGER:
                        ids.append(num)
                        continue
                ids.append(ident)
            self.prerelease = ids

        self.build = m.group(5).split(".") if m.group(5) else []
        self.version = "%d.%d.%d" % (self.major, self.minor, self.patch)
        if self.prerelease:
            self.version += "-" + ".".join(str(i) for i in self.prerelease)

    def compare(self, other):
        return self._compare_main(other) or self._compare_pre(other)

    def _compare_main(self, other):
        for mine, theirs in (
            (self.major, other.major),
            (self.minor, other.minor),
            (self.patch, other.patch),
        ):
            if mine < theirs:
                return -1
            if mine > theirs:
                return 1
        return 0

    def _compare_pre(self, other):
        # NOT having a prerelease is > having one
        if self.prerelease and not other.prerelease:
            return -1
        if not self.prerelease and other.prerelease:
            return 1
        if not self.prerelease and not other.prerelease:
            return 0

        length = max(len(self.prerelease), len(other.prerelease))
        for i in range(length):
            a = self.prerelease[i] if i < len(self.prerelease) else None
            b = other.prerelease[i] if i < len(other.prerelease) else None
            if a is None and b is None:
                return 0
            if b is None:
                return 1
            if a is None:
                return -1
            if a == b and isinstance(a, int) == isinstance(b, int):
                continue
            result = _compare_identifiers(a, b)
            if result != 0:
                return result
        return 0


# --- Comparator (classes/comparator.js) --------------------------------------


class _Any(object):
    """The ANY semver: matches every version."""

    def __repr__(self):  # pragma: no cover - debugging aid
        return "<ANY>"


_ANY = _Any()
_NULL_SET_VALUE = "<0.0.0-0"


def _cmp(version, operator, semver):
    c = version.compare(semver)
    if operator in ("", "="):
        return c == 0
    if operator == ">":
        return c > 0
    if operator == ">=":
        return c >= 0
    if operator == "<":
        return c < 0
    if operator == "<=":
        return c <= 0
    raise ValueError("Invalid operator: %s" % operator)


class Comparator(object):
    __slots__ = ("operator", "semver", "value")

    def __init__(self, comp):
        comp = " ".join(comp.split())
        m = _COMPARATOR_RE.match(comp)
        if m is None:
            raise SemVerError("Invalid comparator: %s" % comp)

        self.operator = m.group(1) if m.group(1) is not None else ""
        if self.operator == "=":
            self.operator = ""

        if m.group(2) is None:
            # a literally empty comparator means "any version"
            self.semver = _ANY
        else:
            self.semver = SemVer(m.group(2))

        if self.semver is _ANY:
            self.value = ""
        else:
            self.value = self.operator + self.semver.version

    def test(self, version):
        if self.semver is _ANY:
            return True
        return _cmp(version, self.operator, self.semver)


# --- range parsing helpers (classes/range.js) --------------------------------


def _is_x(ident):
    return not ident or ident.lower() == "x" or ident == "*"


def _invalid_xrange_order(major, minor, patch):
    return (_is_x(major) and not _is_x(minor)) or (
        _is_x(minor) and patch and not _is_x(patch)
    )


def _replace_caret(comp):
    """^* -> *, ^1.2.3 -> >=1.2.3 <2.0.0-0, ^0.0.3 -> >=0.0.3 <0.0.4-0, ..."""
    m = _CARET_RE.match(comp)
    if m is None:
        return comp
    major, minor, patch, pr = m.group(1), m.group(2), m.group(3), m.group(4)

    if _is_x(major):
        return ""
    if _is_x(minor):
        return ">=%s.0.0 <%d.0.0-0" % (major, int(major) + 1)
    if _is_x(patch):
        if major == "0":
            return ">=%s.%s.0 <%s.%d.0-0" % (major, minor, major, int(minor) + 1)
        return ">=%s.%s.0 <%d.0.0-0" % (major, minor, int(major) + 1)
    if pr:
        if major == "0":
            if minor == "0":
                return ">=0.%s.%s-%s <0.%s.%d-0" % (
                    minor, patch, pr, minor, int(patch) + 1)
            return ">=0.%s.%s-%s <0.%d.0-0" % (
                minor, patch, pr, int(minor) + 1)
        return ">=%s.%s.%s-%s <%d.0.0-0" % (
            major, minor, patch, pr, int(major) + 1)
    if major == "0":
        if minor == "0":
            return ">=0.%s.%s <0.%s.%d-0" % (
                minor, patch, minor, int(patch) + 1)
        return ">=0.%s.%s <0.%d.0-0" % (minor, patch, int(minor) + 1)
    return ">=%s.%s.%s <%d.0.0-0" % (major, minor, patch, int(major) + 1)


def _replace_tilde(comp):
    """~* -> *, ~1.2.3 -> >=1.2.3 <1.3.0-0, ~1.2 -> >=1.2.0 <1.3.0-0, ..."""
    m = _TILDE_RE.match(comp)
    if m is None:
        return comp
    major, minor, patch, pr = m.group(1), m.group(2), m.group(3), m.group(4)

    if _is_x(major):
        return ""
    if _is_x(minor):
        return ">=%s.0.0 <%d.0.0-0" % (major, int(major) + 1)
    if _is_x(patch):
        return ">=%s.%s.0 <%s.%d.0-0" % (major, minor, major, int(minor) + 1)
    if pr:
        return ">=%s.%s.%s-%s <%s.%d.0-0" % (
            major, minor, patch, pr, major, int(minor) + 1)
    return ">=%s.%s.%s <%s.%d.0-0" % (
        major, minor, patch, major, int(minor) + 1)


def _replace_xrange(comp):
    """1.2.x -> >=1.2.0 <1.3.0-0, >1.2 -> >=1.3.0, <=1.2 -> <1.3.0-0, ..."""
    m = _XRANGE_RE.match(comp)
    if m is None:
        return comp
    gtlt = m.group(1) or ""
    major, minor, patch = m.group(2), m.group(3), m.group(4)

    if _invalid_xrange_order(major, minor, patch):
        return comp

    x_major = _is_x(major)
    x_minor = x_major or _is_x(minor)
    x_patch = x_minor or _is_x(patch)
    any_x = x_patch

    if gtlt == "=" and any_x:
        gtlt = ""

    # default options (includePrerelease is False): no "-0" on lower bounds
    if x_major:
        if gtlt == ">" or gtlt == "<":
            # nothing is allowed
            return _NULL_SET_VALUE
        # nothing is forbidden
        return "*"

    if gtlt and any_x:
        # we know patch is an x; replace X with 0
        if x_minor:
            minor = "0"
        patch = "0"

        if gtlt == ">":
            # >1 => >=2.0.0 ; >1.2 => >=1.3.0
            gtlt = ">="
            if x_minor:
                major = str(int(major) + 1)
                minor = "0"
                patch = "0"
            else:
                minor = str(int(minor) + 1)
                patch = "0"
        elif gtlt == "<=":
            # <=0.7.x is actually <0.8.0 ; <=7.x is actually <8.0.0
            gtlt = "<"
            if x_minor:
                major = str(int(major) + 1)
            else:
                minor = str(int(minor) + 1)

        pr = "-0" if gtlt == "<" else ""
        return "%s%s.%s.%s%s" % (gtlt, major, minor, patch, pr)

    if x_minor:
        return ">=%s.0.0 <%d.0.0-0" % (major, int(major) + 1)
    if x_patch:
        return ">=%s.%s.0 <%s.%d.0-0" % (major, minor, major, int(minor) + 1)
    return comp


def _replace_stars(comp):
    # Because * is AND-ed with everything else, just remove the first one.
    return _STAR_RE.sub("", comp.strip(), count=1)


def _parse_comparator_token(comp):
    """Port of classes/range.js parseComparator for a single token."""
    comp = _BUILD_RE.sub("", comp, count=1)
    comp = " ".join(_replace_caret(c) for c in re.split(r"\s+", comp.strip()))
    comp = " ".join(_replace_tilde(c) for c in re.split(r"\s+", comp.strip()))
    comp = " ".join(_replace_xrange(c) for c in re.split(r"\s+", comp))
    comp = _replace_stars(comp)
    return comp


def _hyphen_replace(m):
    (
        left, f_major, f_minor, f_patch, f_pr, f_build,
        right, t_major, t_minor, t_patch, t_pr, t_build,
    ) = m.groups()

    if _is_x(f_major):
        frm = ""
    elif _is_x(f_minor):
        frm = ">=%s.0.0" % f_major
    elif _is_x(f_patch):
        frm = ">=%s.%s.0" % (f_major, f_minor)
    elif f_pr:
        frm = ">=%s" % left
    else:
        frm = ">=%s" % left

    if _is_x(t_major):
        to = ""
    elif _is_x(t_minor):
        to = "<%d.0.0-0" % (int(t_major) + 1)
    elif _is_x(t_patch):
        to = "<%s.%d.0-0" % (t_major, int(t_minor) + 1)
    elif t_pr:
        to = "<=%s.%s.%s-%s" % (t_major, t_minor, t_patch, t_pr)
    else:
        to = "<=%s" % right

    return ("%s %s" % (frm, to)).strip()


# --- Range (classes/range.js) -------------------------------------------------


class Range(object):
    __slots__ = ("raw", "set")

    def __init__(self, range_string):
        if not isinstance(range_string, str):
            raise SemVerError("Invalid SemVer Range: not a string")

        # trim and collapse all whitespace
        raw = _WHITESPACE_G_RE.sub(" ", range_string.strip())
        self.raw = raw

        # split on ||, parse each comparator set, drop empty ones
        sets = []
        for part in raw.split("||"):
            comps = self._parse_range(part.strip())
            if comps:
                sets.append(comps)

        if not sets:
            raise SemVerError("Invalid SemVer Range: %s" % raw)

        if len(sets) > 1:
            first = sets[0]
            sets = [s for s in sets if not self._is_null_set(s)]
            if not sets:
                sets = [first]
            elif len(sets) > 1:
                for s in sets:
                    if len(s) == 1 and s[0].value == "":
                        sets = [s]
                        break

        self.set = sets

    @staticmethod
    def _is_null_set(comps):
        return len(comps) == 1 and comps[0].value == _NULL_SET_VALUE

    @staticmethod
    def _parse_range(part):
        # strip build metadata so it cannot bleed into the versions
        part = _BUILD_G_RE.sub("", part)

        # `1.2.3 - 1.2.4` => `>=1.2.3 <=1.2.4`
        m = _HYPHENRANGE_RE.match(part)
        if m is not None:
            part = _hyphen_replace(m)

        # `> 1.2.3 < 1.2.5` => `>1.2.3 <1.2.5`
        part = _COMPARATORTRIM_RE.sub(
            lambda mm: (mm.group(1) or "") + (mm.group(2) or "") + (mm.group(3) or ""),
            part,
        ).strip()

        # `~ 1.2.3` => `~1.2.3`
        part = _TILDETRIM_RE.sub(r"\g<1>~", part)
        # `^ 1.2.3` => `^1.2.3`
        part = _CARETTRIM_RE.sub(r"\g<1>^", part)

        # at this point the set is ready to be split into comparators
        expanded = " ".join(
            _parse_comparator_token(token) for token in part.split(" ")
        )
        tokens = re.split(r"\s+", expanded)

        comparators = []
        for token in tokens:
            # >=0.0.0 is equivalent to *
            if _GTE0_RE.match(token):
                token = ""
            comparators.append(Comparator(token))

        # if any comparator is the null set, the whole set matches nothing
        for comp in comparators:
            if comp.value == _NULL_SET_VALUE:
                return [comp]

        # don't include the same comparator more than once;
        # if there are several, a bare * comparator is redundant
        by_value = {}
        for comp in comparators:
            by_value[comp.value] = comp
        if len(by_value) > 1:
            by_value.pop("", None)
        return list(by_value.values())

    def test(self, version):
        try:
            semver = SemVer(version)
        except ValueError:
            return False

        for comps in self.set:
            if self._test_set(comps, semver):
                return True
        return False

    @staticmethod
    def _test_set(comps, version):
        for comp in comps:
            if not comp.test(version):
                return False

        if version.prerelease:
            # Find the set of versions that are allowed to have prereleases.
            # For example, ^1.2.3-pr.1 desugars to >=1.2.3-pr.1 <2.0.0
            # That should allow `1.2.3-pr.2` to pass.
            # However, `1.2.4-alpha.notready` should NOT be allowed,
            # even though it's within the range set by the comparators.
            for comp in comps:
                if comp.semver is _ANY:
                    continue
                if comp.semver.prerelease:
                    allowed = comp.semver
                    if (
                        allowed.major == version.major
                        and allowed.minor == version.minor
                        and allowed.patch == version.patch
                    ):
                        return True
            # Version has a -pre, but it's not one of the ones we like.
            return False

        return True


# --- public API (functions/satisfies.js, functions/compare.js) ----------------


def satisfies(version, range_string):
    """True when `version` is inside `range_string`, npm-style."""
    try:
        rng = Range(range_string)
    except Exception:
        return False
    if not isinstance(version, str):
        return False
    return rng.test(version)


def compare(a, b):
    """-1, 0 or 1 comparing two versions; ValueError on an invalid version."""
    return SemVer(a).compare(SemVer(b))
