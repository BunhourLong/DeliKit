"""Version-range checks with node-semver's default semantics.

``semver.py`` checks plugin versions against the version ranges plugin
authors write in their manifests. Authors copy those ranges from
``package.json`` files, so a range must mean exactly what it means to
npm: this module is a faithful port of node-semver v7
(https://github.com/npm/node-semver) with its default options (no
``loose``, no ``includePrerelease``).

- ``satisfies(version, range)`` returns ``True``/``False``; an invalid
  version or an invalid range yields ``False``, never an error.
- ``compare(a, b)`` returns ``-1``/``0``/``1``; an invalid version
  raises ``ValueError``.

Both arguments are always strings. Python standard library only.
"""

import math
import re

__all__ = ["satisfies", "compare"]

# Limits from node-semver's internal/constants.js.
MAX_LENGTH = 256
MAX_SAFE_INTEGER = 9007199254740991
MAX_SAFE_BUILD_LENGTH = MAX_LENGTH - 6

# The exact character set ECMAScript's \s matches (node-semver
# enumerates the same list as WHITESPACE_CHARACTERS).
JS_WHITESPACE = (
    "\t\n\v\f\r \xa0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007"
    "\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff"
)
_WS = "[" + re.escape(JS_WHITESPACE) + "]"
_WS_RE = re.compile(_WS + "+")


def _trim(value):
    """JS String.prototype.trim(): strip ECMAScript whitespace at both ends."""
    return value.strip(JS_WHITESPACE)


# ---------------------------------------------------------------------------
# Version parsing (classes/semver.js + internal/re.js, strict mode)
# ---------------------------------------------------------------------------

_NUMERIC = r"0|[1-9][0-9]*"
_NONNUMERIC = r"[0-9]*[a-zA-Z-][a-zA-Z0-9-]*"
_MAINVERSION = rf"({_NUMERIC})\.({_NUMERIC})\.({_NUMERIC})"
_PRERELEASE_ID = rf"(?:{_NONNUMERIC}|{_NUMERIC})"
_PRERELEASE = rf"(?:-({_PRERELEASE_ID}(?:\.{_PRERELEASE_ID})*))"
_BUILD_ID = r"[0-9A-Za-z-]+"
_BUILD = rf"(?:\+({_BUILD_ID}(?:\.{_BUILD_ID})*))"
_FULLPLAIN = rf"v?{_MAINVERSION}{_PRERELEASE}?{_BUILD}?"

_VERSION_RE = re.compile(rf"\A{_FULLPLAIN}\Z")

_NUMERIC_ID_RE = re.compile(r"[0-9]+\Z")


def _numberify(identifier):
    """Numeric prerelease identifiers become ints, like node-semver's parse."""
    if _NUMERIC_ID_RE.match(identifier):
        num = int(identifier)
        if num < MAX_SAFE_INTEGER:
            return num
    return identifier


class SemVer:
    """A parsed semver version; build metadata is parsed but never compared."""

    def __init__(self, version):
        if not isinstance(version, str):
            raise ValueError(f"Invalid version. Must be a string: {version!r}")
        if len(version) > MAX_LENGTH:
            raise ValueError(f"version is longer than {MAX_LENGTH} characters")
        match = _VERSION_RE.match(_trim(version))
        if match is None:
            raise ValueError(f"Invalid Version: {version}")
        self.raw = version
        self.major = int(match.group(1))
        self.minor = int(match.group(2))
        self.patch = int(match.group(3))
        for name, value in (
            ("major", self.major),
            ("minor", self.minor),
            ("patch", self.patch),
        ):
            if value > MAX_SAFE_INTEGER:
                raise ValueError(f"Invalid {name} version")
        if match.group(4):
            self.prerelease = [_numberify(id) for id in match.group(4).split(".")]
        else:
            self.prerelease = []
        self.build = match.group(5).split(".") if match.group(5) else []
        self.version = f"{self.major}.{self.minor}.{self.patch}"
        if self.prerelease:
            self.version += "-" + ".".join(str(id) for id in self.prerelease)

    def compare(self, other):
        if other.version == self.version:
            return 0
        main = self._compare_main(other)
        return main if main else self._compare_pre(other)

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
        i = 0
        while True:
            mine = self.prerelease[i] if i < len(self.prerelease) else None
            theirs = other.prerelease[i] if i < len(other.prerelease) else None
            if mine is None and theirs is None:
                return 0
            if theirs is None:
                return 1
            if mine is None:
                return -1
            if mine == theirs:
                i += 1
                continue
            return _compare_identifiers(mine, theirs)


def _compare_identifiers(a, b):
    """Port of internal/identifiers.js compareIdentifiers."""
    if isinstance(a, int) and isinstance(b, int):
        return (a > b) - (a < b)
    sa, sb = str(a), str(b)
    anum = _NUMERIC_ID_RE.match(sa) is not None
    bnum = _NUMERIC_ID_RE.match(sb) is not None
    if anum and bnum:
        # JS coerces with +a; beyond 2^53 that compares as doubles.
        ia, ib = int(sa), int(sb)
        if max(ia, ib) <= MAX_SAFE_INTEGER:
            a_num, b_num = ia, ib
        else:
            try:
                a_num, b_num = float(ia), float(ib)
            except OverflowError:
                a_num = math.inf if ia > 0 else -math.inf
                b_num = math.inf if ib > 0 else -math.inf
        if a_num == b_num:
            return 0
        return -1 if a_num < b_num else 1
    if sa == sb:
        return 0
    if anum and not bnum:
        return -1
    if bnum and not anum:
        return 1
    return -1 if sa < sb else 1


# ---------------------------------------------------------------------------
# Comparators (classes/comparator.js)
# ---------------------------------------------------------------------------

_ANY = object()  # Sentinel: the "any version" comparator, node's Comparator.ANY

_GTLT = r"((?:<|>)?=?)"
_COMPARATOR_RE = re.compile(rf"\A{_GTLT}{_WS}*({_FULLPLAIN})\Z|\A\Z")


def _cmp(a, operator, b):
    """Port of functions/cmp.js (options are always the defaults)."""
    if operator in ("", "=", "=="):
        return a.compare(b) == 0
    if operator == ">":
        return a.compare(b) > 0
    if operator == ">=":
        return a.compare(b) >= 0
    if operator == "<":
        return a.compare(b) < 0
    if operator == "<=":
        return a.compare(b) <= 0
    raise ValueError(f"Invalid operator: {operator}")


class Comparator:
    def __init__(self, comp):
        comp = _WS_RE.sub(" ", _trim(comp))
        match = _COMPARATOR_RE.match(comp)
        if match is None:
            raise ValueError(f"Invalid comparator: {comp}")
        self.operator = match.group(1) if match.group(1) is not None else ""
        if self.operator == "=":
            self.operator = ""
        if match.group(2):
            self.semver = SemVer(match.group(2))
            self.value = self.operator + self.semver.version
        else:
            # Literally ">" or "": allow anything.
            self.semver = _ANY
            self.value = ""

    def test(self, version):
        if self.semver is _ANY or version is _ANY:
            return True
        if isinstance(version, str):
            try:
                version = SemVer(version)
            except ValueError:
                return False
        return _cmp(version, self.operator, self.semver)


def _is_null_set(comparator):
    return comparator.value == "<0.0.0-0"


def _is_any(comparator):
    return comparator.value == ""


# ---------------------------------------------------------------------------
# Range parsing (classes/range.js + internal/re.js)
# ---------------------------------------------------------------------------

_VS = "[v=" + re.escape(JS_WHITESPACE) + "]"
_XRANGE_ID = rf"{_NUMERIC}|x|X|\*"
_XRANGEPLAIN = (
    rf"{_VS}*({_XRANGE_ID})"
    rf"(?:\.({_XRANGE_ID})"
    rf"(?:\.({_XRANGE_ID})"
    rf"(?:{_PRERELEASE})?"
    rf"{_BUILD}?"
    rf")?)?"
)

_XRANGE_RE = re.compile(rf"\A{_GTLT}{_WS}*{_XRANGEPLAIN}\Z")

_LONETILDE = r"~>?"
_TILDE_RE = re.compile(rf"\A(?:{_LONETILDE}){_XRANGEPLAIN}\Z")
_TILDETRIM_RE = re.compile(rf"({_WS}*)(?:{_LONETILDE}){_WS}+")

_CARET_RE = re.compile(rf"\A\^{_XRANGEPLAIN}\Z")
_CARETTRIM_RE = re.compile(rf"({_WS}*)\^{_WS}+")

_HYPHENRANGE_RE = re.compile(
    rf"\A{_WS}*(?P<lo>{_XRANGEPLAIN}){_WS}+-{_WS}+(?P<hi>{_XRANGEPLAIN}){_WS}*\Z"
)

_STAR_RE = re.compile(r"(<|>)?=?" + _WS + r"*\*")
_GTE0_RE = re.compile(rf"\A{_WS}*>={_WS}*0\.0\.0{_WS}*\Z")

_BUILD_RE = re.compile(_BUILD)


def _is_x(identifier):
    return not identifier or identifier.lower() == "x" or identifier == "*"


def _replace_comparator_whitespace(match):
    return match.group(1) + "~"


def _replace_caret_whitespace(match):
    return match.group(1) + "^"


def _hyphen_replace(match):
    """Port of range.js hyphenReplace with includePrerelease=false."""
    f_maj, f_min, f_pat, f_pre = match.group(2), match.group(3), match.group(4), match.group(5)
    t_maj, t_min, t_pat, t_pre = match.group(8), match.group(9), match.group(10), match.group(11)
    lo = match.group("lo")
    hi = match.group("hi")

    if _is_x(f_maj):
        lo = ""
    elif _is_x(f_min):
        lo = f">={f_maj}.0.0"
    elif _is_x(f_pat):
        lo = f">={f_maj}.{f_min}.0"
    else:
        lo = f">={lo}"

    if _is_x(t_maj):
        hi = ""
    elif _is_x(t_min):
        hi = f"<{int(t_maj) + 1}.0.0-0"
    elif _is_x(t_pat):
        hi = f"<{t_maj}.{int(t_min) + 1}.0-0"
    elif t_pre:
        hi = f"<={t_maj}.{t_min}.{t_pat}-{t_pre}"
    else:
        hi = f"<={hi}"

    return _trim(f"{lo} {hi}")


def _invalid_xrange_order(maj, minor, patch):
    return (_is_x(maj) and not _is_x(minor)) or (
        _is_x(minor) and patch and not _is_x(patch)
    )


def _replace_tildes(comp):
    return " ".join(_replace_tilde(c) for c in re.split(_WS + "+", _trim(comp)))


def _replace_tilde(comp):
    match = _TILDE_RE.match(comp)
    if match is None:
        return comp
    maj, minor, patch, pre = match.group(1), match.group(2), match.group(3), match.group(4)
    if _is_x(maj):
        return ""
    if _is_x(minor):
        return f">={maj}.0.0 <{int(maj) + 1}.0.0-0"
    if _is_x(patch):
        return f">={maj}.{minor}.0 <{maj}.{int(minor) + 1}.0-0"
    if pre:
        return f">={maj}.{minor}.{patch}-{pre} <{maj}.{int(minor) + 1}.0-0"
    return f">={maj}.{minor}.{patch} <{maj}.{int(minor) + 1}.0-0"


def _replace_carets(comp):
    return " ".join(_replace_caret(c) for c in re.split(_WS + "+", _trim(comp)))


def _replace_caret(comp):
    match = _CARET_RE.match(comp)
    if match is None:
        return comp
    maj, minor, patch, pre = match.group(1), match.group(2), match.group(3), match.group(4)
    if _is_x(maj):
        return ""
    if _is_x(minor):
        return f">={maj}.0.0 <{int(maj) + 1}.0.0-0"
    if _is_x(patch):
        if maj == "0":
            return f">={maj}.{minor}.0 <{maj}.{int(minor) + 1}.0-0"
        return f">={maj}.{minor}.0 <{int(maj) + 1}.0.0-0"
    if pre:
        if maj == "0":
            if minor == "0":
                return f">={maj}.{minor}.{patch}-{pre} <{maj}.{minor}.{int(patch) + 1}-0"
            return f">={maj}.{minor}.{patch}-{pre} <{maj}.{int(minor) + 1}.0-0"
        return f">={maj}.{minor}.{patch}-{pre} <{int(maj) + 1}.0.0-0"
    if maj == "0":
        if minor == "0":
            return f">={maj}.{minor}.{patch} <{maj}.{minor}.{int(patch) + 1}-0"
        return f">={maj}.{minor}.{patch} <{maj}.{int(minor) + 1}.0-0"
    return f">={maj}.{minor}.{patch} <{int(maj) + 1}.0.0-0"


def _replace_xranges(comp):
    return " ".join(_replace_xrange(c) for c in re.split(_WS + "+", comp))


def _replace_xrange(comp):
    comp = _trim(comp)
    match = _XRANGE_RE.match(comp)
    if match is None:
        return comp
    gtlt, maj, minor, patch = match.group(1), match.group(2), match.group(3), match.group(4)
    if _invalid_xrange_order(maj, minor, patch):
        return comp
    x_maj = _is_x(maj)
    x_min = x_maj or _is_x(minor)
    x_pat = x_min or _is_x(patch)
    any_x = x_pat

    if gtlt == "=" and any_x:
        gtlt = ""
    pre = ""  # includePrerelease is always false

    if x_maj:
        if gtlt == ">" or gtlt == "<":
            return "<0.0.0-0"
        return "*"
    if gtlt and any_x:
        # We know patch is an x, because we have any x at all.
        if x_min:
            minor = "0"
        patch = "0"
        if gtlt == ">":
            # >1 => >=2.0.0; >1.2 => >=1.3.0
            gtlt = ">="
            if x_min:
                maj = str(int(maj) + 1)
                minor = "0"
                patch = "0"
            else:
                minor = str(int(minor) + 1)
                patch = "0"
        elif gtlt == "<=":
            # <=0.7.x is actually <0.8.0, since any 0.7.x should pass.
            gtlt = "<"
            if x_min:
                maj = str(int(maj) + 1)
            else:
                minor = str(int(minor) + 1)
        if gtlt == "<":
            pre = "-0"
        return f"{gtlt}{maj}.{minor}.{patch}{pre}"
    if x_min:
        return f">={maj}.0.0 <{int(maj) + 1}.0.0-0"
    if x_pat:
        return f">={maj}.{minor}.0 <{maj}.{int(minor) + 1}.0-0"
    return comp


def _replace_stars(comp):
    # Because * is AND-ed with everything else in the comparator,
    # and '' means "any version", just remove the *s entirely.
    return _STAR_RE.sub("", _trim(comp), count=1)


def _replace_gte0(comp):
    # >=0.0.0 is equivalent to *
    comp = _trim(comp)
    return "" if _GTE0_RE.match(comp) else comp


def _parse_comparator(comp):
    comp = _BUILD_RE.sub("", comp, count=1)
    comp = _replace_carets(comp)
    comp = _replace_tildes(comp)
    comp = _replace_xranges(comp)
    comp = _replace_stars(comp)
    return comp


# The rest of this section ports internal/trim-comparator-whitespace.js:
# it joins an operator to its version ("> 1.2.3" -> ">1.2.3") without
# regex backtracking, reproducing the old COMPARATORTRIM regex's match
# boundaries. Positions count from zero.


def _at(text, index):
    return text[index] if 0 <= index < len(text) else None


def _is_whitespace(char):
    return char is not None and char in JS_WHITESPACE


def _is_version_prefix(char):
    return char == "v" or char == "=" or _is_whitespace(char)


def _is_digit(char):
    return char is not None and "0" <= char <= "9"


def _is_letter(char):
    return char is not None and (
        ("a" <= char <= "z") or ("A" <= char <= "Z")
    )


def _is_identifier_character(char):
    return _is_digit(char) or _is_letter(char) or char == "-"


def _is_version_start(char):
    return _is_digit(char) or char in ("x", "X", "*")


def _find_digits_end_index(text, start, limit, runs):
    if not _is_digit(_at(text, start)):
        return start
    if runs["start"] <= start < runs["end"]:
        return min(start + limit, runs["end"])
    if runs["prev_start"] <= start < runs["prev_end"]:
        return min(start + limit, runs["prev_end"])
    end = start + 1
    while _is_digit(_at(text, end)):
        end += 1
    runs["prev_start"] = runs["start"]
    runs["prev_end"] = runs["end"]
    runs["start"] = start
    runs["end"] = end
    return min(start + limit, end)


def _find_version_number_end_index(text, start, loose, runs):
    # Strict mode reads just the first zero in 012.
    if not loose and _at(text, start) == "0":
        return start + 1
    return _find_digits_end_index(
        text, start, MAX_LENGTH if loose else MAX_LENGTH + 1, runs
    )


def _find_prerelease_identifier_end_index(text, start, loose, runs):
    digits_end = _find_digits_end_index(text, start, MAX_LENGTH, runs)
    char = _at(text, digits_end)
    # The legacy regex tries a nonnumeric identifier before a numeric one.
    if _is_letter(char) or char == "-":
        end = digits_end + 1
        limit = end + MAX_SAFE_BUILD_LENGTH
        while end < limit and _is_identifier_character(_at(text, end)):
            end += 1
        return end
    return _find_version_number_end_index(text, start, loose, runs)


def _find_prerelease_end_index(text, start, loose, runs):
    hyphen = _at(text, start) == "-"
    if not loose and not hyphen:
        return start
    identifier_start = start + (1 if hyphen else 0)
    end = _find_prerelease_identifier_end_index(text, identifier_start, loose, runs)
    if end == identifier_start:
        if not loose or not hyphen:
            return start
        end = _find_prerelease_identifier_end_index(text, start, loose, runs)
    while _at(text, end) == ".":
        following = _find_prerelease_identifier_end_index(text, end + 1, loose, runs)
        if following == end + 1:
            break
        end = following
    return end


def _find_build_identifier_end_index(text, start):
    end = start
    while end - start < MAX_SAFE_BUILD_LENGTH and _is_identifier_character(
        _at(text, end)
    ):
        end += 1
    return end


def _find_build_end_index(text, start):
    if _at(text, start) != "+":
        return start
    end = _find_build_identifier_end_index(text, start + 1)
    if end == start + 1:
        return start
    while _at(text, end) == ".":
        following = _find_build_identifier_end_index(text, end + 1)
        if following == end + 1:
            break
        end = following
    return end


def _find_loose_full_version_end_index(text, start, runs):
    end = start
    for component in range(3):
        following = _find_version_number_end_index(text, end, True, runs)
        if following == end:
            return start
        end = following
        if component < 2:
            if _at(text, end) != ".":
                return start
            end += 1
    prerelease_end = _find_prerelease_end_index(text, end, True, runs)
    return _find_build_end_index(text, prerelease_end)


def _find_partial_version_component_end_index(text, start, runs):
    if _is_digit(_at(text, start)):
        return _find_version_number_end_index(text, start, False, runs)
    return start + 1 if _is_version_start(_at(text, start)) else start


def _find_partial_version_end_index(text, start, runs):
    end = _find_partial_version_component_end_index(text, start, runs)
    for _ in range(2):
        if _at(text, end) != ".":
            return end
        following = _find_partial_version_component_end_index(text, end + 1, runs)
        if following == end + 1:
            return end
        end = following
    prerelease_end = _find_prerelease_end_index(text, end, False, runs)
    return _find_build_end_index(text, prerelease_end)


def _find_version_end_index(text, start, runs):
    full_version_end = _find_loose_full_version_end_index(text, start, runs)
    if full_version_end != start:
        return full_version_end
    return _find_partial_version_end_index(text, start, runs)


def _find_removable_whitespace_index(text, match_start):
    position = match_start
    if _is_whitespace(_at(text, position)):
        position += 1
    char = _at(text, position)
    if char == "<" or char == ">":
        position += 1
    if _at(text, position) == "=":
        position += 1
    return position if _is_whitespace(_at(text, position)) else -1


def _trim_comparator_whitespace(range_str):
    result = []
    copy_from = 0
    cursor = 0
    runs = {"start": -1, "end": -1, "prev_start": -1, "prev_end": -1}
    length = len(range_str)
    while cursor < length:
        match_start = cursor
        if range_str[cursor] == "<" or range_str[cursor] == ">":
            cursor += 1
        elif not _is_version_prefix(range_str[cursor]) and not _is_version_start(
            range_str[cursor]
        ):
            cursor += 1
            continue
        # Consume a v/=/whitespace run once, even when no version follows it.
        while cursor < length and _is_version_prefix(range_str[cursor]):
            cursor += 1
        if not _is_version_start(_at(range_str, cursor)):
            continue
        removable = _find_removable_whitespace_index(range_str, match_start)
        if removable != -1:
            result.append(range_str[copy_from:removable])
            copy_from = removable + 1
        # Skip the entire match, so a prerelease's trailing v cannot be
        # reconsidered as the prefix of another version.
        cursor = _find_version_end_index(range_str, cursor, runs)
    return "".join(result) + range_str[copy_from:]


class Range:
    def __init__(self, range_str):
        if not isinstance(range_str, str):
            raise ValueError(f"Invalid range. Must be a string: {range_str!r}")
        self.raw = _WS_RE.sub(" ", _trim(range_str))

        # First, split on ||
        self.set = []
        for part in self.raw.split("||"):
            comparators = self._parse_range(_trim(part))
            # Throw out any comparator lists that are empty.
            if comparators:
                self.set.append(comparators)

        if not self.set:
            raise ValueError(f"Invalid SemVer Range: {self.raw}")

        # If we have any that are not the null set, throw out null sets.
        if len(self.set) > 1:
            first = self.set[0]
            self.set = [c for c in self.set if not _is_null_set(c[0])]
            if not self.set:
                self.set = [first]
            elif len(self.set) > 1:
                # If we have any that are *, then the range is just *
                for comparators in self.set:
                    if len(comparators) == 1 and _is_any(comparators[0]):
                        self.set = [comparators]
                        break

    def _parse_range(self, range_str):
        # Strip build metadata so it can't bleed into the version.
        range_str = _BUILD_RE.sub("", range_str)
        # `1.2.3 - 1.2.4` => `>=1.2.3 <=1.2.4`
        range_str = _HYPHENRANGE_RE.sub(_hyphen_replace, range_str, count=1)
        # `> 1.2.3 < 1.2.5` => `>1.2.3 <1.2.5`
        range_str = _trim_comparator_whitespace(range_str)
        # `~ 1.2.3` => `~1.2.3`
        range_str = _TILDETRIM_RE.sub(_replace_comparator_whitespace, range_str)
        # `^ 1.2.3` => `^1.2.3`
        range_str = _CARETTRIM_RE.sub(_replace_caret_whitespace, range_str)

        # At this point, the range is completely trimmed and ready to be
        # split into comparators.
        comparators = [_parse_comparator(c) for c in range_str.split(" ")]
        parts = re.split(_WS + "+", " ".join(comparators))
        parts = [_replace_gte0(part) for part in parts]

        # If any comparators are the null set, then replace with JUST null
        # set. If more than one comparator, remove any * comparators. Also,
        # don't include the same comparator more than once.
        range_map = {}
        comparators = [Comparator(part) for part in parts]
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
        return any(_test_set(comparators, version) for comparators in self.set)


def _test_set(comparators, version):
    for comparator in comparators:
        if not comparator.test(version):
            return False

    if version.prerelease:
        # Find the set of versions that are allowed to have prereleases.
        # For example, ^1.2.3-pr.1 desugars to >=1.2.3-pr.1 <2.0.0. That
        # should allow `1.2.3-pr.2` to pass. However, `1.2.4-alpha.notready`
        # should NOT be allowed, even though it's within the range set by
        # the comparators.
        for comparator in comparators:
            if comparator.semver is _ANY:
                continue
            if comparator.semver.prerelease:
                allowed = comparator.semver
                if (
                    allowed.major == version.major
                    and allowed.minor == version.minor
                    and allowed.patch == version.patch
                ):
                    return True
        # Version has a -pre, but it's not one of the ones we like.
        return False

    return True


# ---------------------------------------------------------------------------
# Public API (functions/satisfies.js + functions/compare.js)
# ---------------------------------------------------------------------------

def satisfies(version, range_str):
    try:
        return Range(range_str).test(version)
    except ValueError:
        return False


def compare(a, b):
    return SemVer(a).compare(SemVer(b))
