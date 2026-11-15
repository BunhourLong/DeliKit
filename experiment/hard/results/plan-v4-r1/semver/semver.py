"""npm/node-semver-compatible semantic version handling (default options).

`satisfies(version, range)` and `compare(a, b)` reproduce the behaviour of
node-semver (https://github.com/npm/node-semver) with its default options
(no ``loose``, no ``includePrerelease``):

- strict version grammar: ``MAJOR.MINOR.PATCH`` with an optional lowercase
  ``v`` prefix, optional ``-prerelease`` (dot-separated identifiers of
  alphanumerics-with-hyphen or numerals without leading zeros) and optional
  ``+build`` metadata (ignored in comparisons);
- ranges: ``||`` unions, space-separated comparator sets, operators
  ``= > >= < <=``, tilde ``~``, caret ``^``, hyphen ranges and
  ``x``/``X``/``*`` wildcards, desugared exactly as node-semver's
  ``lib/ranges/range.js`` does;
- the default prerelease rule: a version with a prerelease only satisfies a
  comparator set if some comparator in that set has a prerelease with the
  same [major, minor, patch] tuple (so ``*`` and empty ranges never match
  prereleases).

Python standard library only.
"""

import re

__all__ = ['satisfies', 'compare']

MAX_LENGTH = 256
MAX_SAFE_INTEGER = 9007199254740991
MAX_SAFE_BUILD_LENGTH = MAX_LENGTH - 6


class _SemverError(ValueError):
    """Base for invalid versions and ranges (ValueError so `compare` raises
    ValueError on invalid versions as required)."""


class _InvalidVersion(_SemverError):
    pass


class _InvalidRange(_SemverError):
    pass


# --------------------------------------------------------------------------
# Grammar (strict node-semver regexes, ported from internal/re.js).
# JS \s and \d are emulated explicitly: \d as [0-9] and \s as the exact set
# of ECMAScript whitespace characters.
# --------------------------------------------------------------------------

_S = r' \t\n\v\f\r\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff'
_WS = '[' + _S + ']'
_WS_PLUS = _WS + '+'
_WS_STAR = _WS + '*'
_WS_RUN_RE = re.compile(_WS_PLUS)

_NUMERIC = r'0|[1-9][0-9]*'
_NUMERIC_ID_RE = re.compile(r'[0-9]+\Z')
_NONNUMERIC = r'[0-9]*[a-zA-Z-][a-zA-Z0-9-]*'
_PRE_ID = r'(?:' + _NONNUMERIC + r'|' + _NUMERIC + r')'
_PRERELEASE = r'(?:-(' + _PRE_ID + r'(?:\.' + _PRE_ID + r')*))'
_BUILD_ID = r'[a-zA-Z0-9-]+'
_BUILD = r'(?:\+(' + _BUILD_ID + r'(?:\.' + _BUILD_ID + r')*))'
_MAINVERSION = (r'(' + _NUMERIC + r')\.(' + _NUMERIC + r')\.(' + _NUMERIC + r')')

FULLPLAIN = (r'v?' + _MAINVERSION + _PRERELEASE + r'?' + _BUILD + r'?')
FULL_RE = re.compile(r'\A' + FULLPLAIN + r'\Z')

_XRI = _NUMERIC + r'|x|X|\*'
_XRANGEPLAIN = ('[v' + _S + r']*(' + _XRI + r')'
                r'(?:\.(' + _XRI + r')(?:\.(' + _XRI + r')(?:'
                + _PRERELEASE + r')?' + _BUILD + r'?)?)?')

XRANGE_RE = re.compile(r'\A((?:<|>)?=?)' + _WS_STAR + _XRANGEPLAIN + r'\Z')
TILDE_RE = re.compile(r'\A(?:~>?)' + _XRANGEPLAIN + r'\Z')
CARET_RE = re.compile(r'\A\^' + _XRANGEPLAIN + r'\Z')
HYPHEN_RE = re.compile(r'\A' + _WS_STAR + r'(' + _XRANGEPLAIN + r')'
                       + _WS_PLUS + r'-' + _WS_PLUS + r'(' + _XRANGEPLAIN + r')'
                       + _WS_STAR + r'\Z')
COMPARATOR_RE = re.compile(r'((?:<|>)?=?)' + _WS_STAR + r'(' + FULLPLAIN + r')|')
GTE0_RE = re.compile(r'\A' + _WS_STAR + r'>=' + _WS_STAR + r'0\.0\.0'
                     + _WS_STAR + r'\Z')
BUILD_RE = re.compile(_BUILD)
STAR_RE = re.compile(r'(?:<|>)?=?' + _WS_STAR + r'\*')
TILDETRIM_RE = re.compile(r'([' + _S + r']*)~>?([' + _S + r']+)')
CARETTRIM_RE = re.compile(r'([' + _S + r']*)\^([' + _S + r']+)')


def _js_trim(s):
    """String.prototype.trim (the exact ECMAScript whitespace set)."""
    return s.strip(''.join(_JS_WS_CHARS))


_JS_WS_CHARS = frozenset(
    '\t\n\v\f\r \u00a0\u1680\u2028\u2029\u202f\u205f\u3000\ufeff'
    + ''.join(chr(c) for c in range(0x2000, 0x200b))
)


def _is_x(ident):
    """range.js isX(): !id || id.toLowerCase() === 'x' || id === '*'."""
    return not ident or ident.lower() == 'x' or ident == '*'


def _invalid_xrange_order(M, m, p):
    return (_is_x(M) and not _is_x(m)) or (_is_x(m) and bool(p) and not _is_x(p))


# --------------------------------------------------------------------------
# Versions (classes/semver.js, strict mode).
# --------------------------------------------------------------------------

class _SemVer(object):
    __slots__ = ('raw', 'major', 'minor', 'patch', 'prerelease', 'build',
                 'version')

    def __init__(self, version):
        if isinstance(version, _SemVer):
            version = version.version
        if not isinstance(version, str):
            raise _InvalidVersion(
                'Invalid version. Must be a string. Got type "%s".'
                % type(version).__name__)
        if len(version) > MAX_LENGTH:
            raise _InvalidVersion(
                'version is longer than %d characters' % MAX_LENGTH)
        match = FULL_RE.fullmatch(_js_trim(version))
        if not match:
            raise _InvalidVersion('Invalid Version: %s' % version)
        self.raw = version
        self.major = int(match.group(1))
        self.minor = int(match.group(2))
        self.patch = int(match.group(3))
        for name, value in (('major', self.major), ('minor', self.minor),
                            ('patch', self.patch)):
            if value > MAX_SAFE_INTEGER or value < 0:
                raise _InvalidVersion('Invalid %s version' % name)
        if match.group(4) is None:
            self.prerelease = []
        else:
            self.prerelease = []
            for ident in match.group(4).split('.'):
                if _NUMERIC_ID_RE.fullmatch(ident):
                    num = int(ident)
                    if 0 <= num < MAX_SAFE_INTEGER:
                        self.prerelease.append(num)
                        continue
                self.prerelease.append(ident)
        self.build = match.group(5).split('.') if match.group(5) else []
        self.version = '%d.%d.%d' % (self.major, self.minor, self.patch)
        if self.prerelease:
            self.version += '-' + '.'.join(str(x) for x in self.prerelease)

    def compare(self, other):
        if other.version == self.version:
            return 0
        for name in ('major', 'minor', 'patch'):
            mine, theirs = getattr(self, name), getattr(other, name)
            if mine != theirs:
                return -1 if mine < theirs else 1
        return self._compare_pre(other)

    def _compare_pre(self, other):
        # NOT having a prerelease is > having one.
        if self.prerelease and not other.prerelease:
            return -1
        if other.prerelease and not self.prerelease:
            return 1
        if not self.prerelease and not other.prerelease:
            return 0
        i = 0
        while True:
            a = self.prerelease[i] if i < len(self.prerelease) else None
            b = other.prerelease[i] if i < len(other.prerelease) else None
            if a is None and b is None:
                return 0
            if b is None:
                return 1
            if a is None:
                return -1
            if a != b:
                return _compare_identifiers(a, b)
            i += 1


def _is_numeric(ident):
    if isinstance(ident, int):
        return True
    return isinstance(ident, str) and _NUMERIC_ID_RE.fullmatch(ident) is not None


def _compare_identifiers(a, b):
    """internal/identifiers.js compareIdentifiers."""
    if isinstance(a, int) and isinstance(b, int):
        return 0 if a == b else (-1 if a < b else 1)
    anum = _is_numeric(a)
    bnum = _is_numeric(b)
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


# --------------------------------------------------------------------------
# Comparators (classes/comparator.js, strict mode).
# --------------------------------------------------------------------------

class _Any(object):
    """Comparator.ANY sentinel."""


ANY = _Any()


def _cmp(version, operator, semver):
    """functions/cmp.js (no loose)."""
    order = version.compare(semver)
    if operator in ('', '='):
        return order == 0
    if operator == '>':
        return order > 0
    if operator == '>=':
        return order >= 0
    if operator == '<':
        return order < 0
    if operator == '<=':
        return order <= 0
    raise _InvalidRange('Invalid operator: %s' % operator)


class _Comparator(object):
    __slots__ = ('operator', 'semver', 'value')

    def __init__(self, comp):
        comp = ' '.join(comp.strip().split())
        match = COMPARATOR_RE.fullmatch(comp)
        if not match:
            raise _InvalidRange('Invalid comparator: %s' % comp)
        self.operator = match.group(1) if match.group(1) is not None else ''
        if self.operator == '=':
            self.operator = ''
        if not match.group(2):
            self.semver = ANY
        else:
            self.semver = _SemVer(match.group(2))
        self.value = '' if self.semver is ANY else self.operator + self.semver.version

    def test(self, version):
        if self.semver is ANY or version is ANY:
            return True
        if isinstance(version, str):
            try:
                version = _SemVer(version)
            except _SemverError:
                return False
        return _cmp(version, self.operator, self.semver)


def _is_null_set(comp):
    return comp.value == '<0.0.0-0'


def _is_any(comp):
    return comp.value == ''


# --------------------------------------------------------------------------
# Comparator desugaring (lib/ranges/range.js, strict, no includePrerelease).
# --------------------------------------------------------------------------

def _replace_caret(comp):
    match = CARET_RE.fullmatch(comp)
    if not match:
        return comp
    M, m, p, pr = match.group(1), match.group(2), match.group(3), match.group(4)
    if _is_x(M):
        return ''
    if _is_x(m):
        return '>=%s.0.0 <%d.0.0-0' % (M, int(M) + 1)
    if _is_x(p):
        if M == '0':
            return '>=%s.%s.0 <%s.%d.0-0' % (M, m, M, int(m) + 1)
        return '>=%s.%s.0 <%d.0.0-0' % (M, m, int(M) + 1)
    if pr:
        if M == '0':
            if m == '0':
                return '>=%s.%s.%s-%s <%s.%s.%d-0' % (M, m, p, pr, M, m, int(p) + 1)
            return '>=%s.%s.%s-%s <%s.%d.0-0' % (M, m, p, pr, M, int(m) + 1)
        return '>=%s.%s.%s-%s <%d.0.0-0' % (M, m, p, pr, int(M) + 1)
    if M == '0':
        if m == '0':
            return '>=%s.%s.%s <%s.%s.%d-0' % (M, m, p, M, m, int(p) + 1)
        return '>=%s.%s.%s <%s.%d.0-0' % (M, m, p, M, int(m) + 1)
    return '>=%s.%s.%s <%d.0.0-0' % (M, m, p, int(M) + 1)


def _replace_tilde(comp):
    match = TILDE_RE.fullmatch(comp)
    if not match:
        return comp
    M, m, p, pr = match.group(1), match.group(2), match.group(3), match.group(4)
    if _is_x(M):
        return ''
    if _is_x(m):
        return '>=%s.0.0 <%d.0.0-0' % (M, int(M) + 1)
    if _is_x(p):
        return '>=%s.%s.0 <%s.%d.0-0' % (M, m, M, int(m) + 1)
    if pr:
        return '>=%s.%s.%s-%s <%s.%d.0-0' % (M, m, p, pr, M, int(m) + 1)
    return '>=%s.%s.%s <%s.%d.0-0' % (M, m, p, M, int(m) + 1)


def _replace_xrange(comp):
    comp = comp.strip()
    match = XRANGE_RE.fullmatch(comp)
    if not match:
        return comp
    gtlt, M, m, p = match.group(1), match.group(2), match.group(3), match.group(4)
    if _invalid_xrange_order(M, m, p):
        return comp
    xM = _is_x(M)
    xm = xM or _is_x(m)
    xp = xm or _is_x(p)
    any_x = xp
    if gtlt == '=' and any_x:
        gtlt = ''
    pr = ''  # no includePrerelease
    ret = comp
    if xM:
        if gtlt == '>' or gtlt == '<':
            ret = '<0.0.0-0'  # nothing is allowed
        else:
            ret = '*'  # nothing is forbidden
    elif gtlt and any_x:
        if xm:
            m = 0
        p = 0
        if gtlt == '>':
            # >1 => >=2.0.0; >1.2 => >=1.3.0
            gtlt = '>='
            if xm:
                M = int(M) + 1
                m = 0
                p = 0
            else:
                m = int(m) + 1
                p = 0
        elif gtlt == '<=':
            # <=0.7.x is actually <0.8.0
            gtlt = '<'
            if xm:
                M = int(M) + 1
            else:
                m = int(m) + 1
        if gtlt == '<':
            pr = '-0'
        ret = '%s%s.%s.%s%s' % (gtlt, M, m, p, pr)
    elif xm:
        ret = '>=%s.0.0 <%d.0.0-0' % (M, int(M) + 1)
    elif xp:
        ret = '>=%s.%s.0 <%s.%d.0-0' % (M, m, M, int(m) + 1)
    return ret


def _split_ws(comp):
    return _WS_RUN_RE.split(comp)


def _replace_carets(comp):
    return ' '.join(_replace_caret(c) for c in _split_ws(comp.strip()))


def _replace_tildes(comp):
    return ' '.join(_replace_tilde(c) for c in _split_ws(comp.strip()))


def _replace_xranges(comp):
    return ' '.join(_replace_xrange(c) for c in _split_ws(comp))


def _replace_stars(comp):
    # Because * is AND-ed with everything else in the comparator,
    # and '' means "any version", just remove the *s entirely.
    return STAR_RE.sub('', comp.strip(), count=1)


def _parse_comparator(comp):
    comp = BUILD_RE.sub('', comp, count=1)
    comp = _replace_carets(comp)
    comp = _replace_tildes(comp)
    comp = _replace_xranges(comp)
    comp = _replace_stars(comp)
    return comp


def _replace_gte0(comp):
    # >=0.0.0 is equivalent to *
    return GTE0_RE.sub('', comp.strip())


def _hyphen_replace(match):
    # M, m, patch, prerelease, build
    from_ = match.group(1)
    fM, fm, fp, fpr = match.group(2), match.group(3), match.group(4), match.group(5)
    to_ = match.group(7)
    tM, tm, tp, tpr = match.group(8), match.group(9), match.group(10), match.group(11)
    if _is_x(fM):
        from_ = ''
    elif _is_x(fm):
        from_ = '>=%s.0.0' % fM
    elif _is_x(fp):
        from_ = '>=%s.%s.0' % (fM, fm)
    else:
        from_ = '>=%s' % from_
    if _is_x(tM):
        to_ = ''
    elif _is_x(tm):
        to_ = '<%d.0.0-0' % (int(tM) + 1)
    elif _is_x(tp):
        to_ = '<%s.%d.0-0' % (tM, int(tm) + 1)
    elif tpr:
        to_ = '<=%s.%s.%s-%s' % (tM, tm, tp, tpr)
    else:
        to_ = '<=%s' % to_
    return ('%s %s' % (from_, to_)).strip()


# --------------------------------------------------------------------------
# trimComparatorWhitespace (internal/trim-comparator-whitespace.js).
# Joins an operator to its version, turning `> 1.2.3` into `>1.2.3`.
# --------------------------------------------------------------------------

def _is_whitespace(ch):
    return ch is not None and ch in _JS_WS_CHARS


def _is_digit(ch):
    return ch is not None and '0' <= ch <= '9'


def _is_letter(ch):
    return ch is not None and (('a' <= ch <= 'z') or ('A' <= ch <= 'Z'))


def _is_identifier_character(ch):
    return _is_digit(ch) or _is_letter(ch) or ch == '-'


def _is_version_prefix(ch):
    return ch == 'v' or ch == '=' or _is_whitespace(ch)


def _is_version_start(ch):
    return _is_digit(ch) or ch == 'x' or ch == 'X' or ch == '*'


def _find_digits_end_index(s, start, limit, digit_runs):
    """End (exclusive) of a digit run, at most `limit` digits."""
    if not _is_digit(_at(s, start)):
        return start
    if digit_runs[0] <= start < digit_runs[1]:
        return min(start + limit, digit_runs[1])
    if digit_runs[2] <= start < digit_runs[3]:
        return min(start + limit, digit_runs[3])
    end = start + 1
    while _is_digit(_at(s, end)):
        end += 1
    # A failed full version can rewind from its second run to its first.
    digit_runs[2], digit_runs[3] = digit_runs[0], digit_runs[1]
    digit_runs[0], digit_runs[1] = start, end
    return min(start + limit, end)


def _at(s, i):
    return s[i] if i < len(s) else None


def _find_version_number_end_index(s, start, loose, digit_runs):
    if not loose and _at(s, start) == '0':
        return start + 1
    return _find_digits_end_index(s, start, MAX_LENGTH if loose else MAX_LENGTH + 1,
                                  digit_runs)


def _find_prerelease_identifier_end_index(s, start, loose, digit_runs):
    digits_end = _find_digits_end_index(s, start, MAX_LENGTH, digit_runs)
    # The legacy regex tries a nonnumeric identifier before a numeric one.
    nxt = _at(s, digits_end)
    if _is_letter(nxt) or nxt == '-':
        end = digits_end + 1
        limit = end + MAX_SAFE_BUILD_LENGTH
        while end < limit and _is_identifier_character(_at(s, end)):
            end += 1
        return end
    return _find_version_number_end_index(s, start, loose, digit_runs)


def _find_prerelease_end_index(s, start, loose, digit_runs):
    hyphen = _at(s, start) == '-'
    if not loose and not hyphen:
        return start
    identifier_start = start + (1 if hyphen else 0)
    end = _find_prerelease_identifier_end_index(s, identifier_start, loose,
                                                digit_runs)
    if end == identifier_start:
        if not loose or not hyphen:
            return start
        end = _find_prerelease_identifier_end_index(s, start, loose, digit_runs)
    while _at(s, end) == '.':
        nxt = _find_prerelease_identifier_end_index(s, end + 1, loose, digit_runs)
        if nxt == end + 1:
            break
        end = nxt
    return end


def _find_build_identifier_end_index(s, start):
    end = start
    while end - start < MAX_SAFE_BUILD_LENGTH and _is_identifier_character(_at(s, end)):
        end += 1
    return end


def _find_build_end_index(s, start):
    if _at(s, start) != '+':
        return start
    end = _find_build_identifier_end_index(s, start + 1)
    if end == start + 1:
        return start
    while _at(s, end) == '.':
        nxt = _find_build_identifier_end_index(s, end + 1)
        if nxt == end + 1:
            break
        end = nxt
    return end


def _find_loose_full_version_end_index(s, start, digit_runs):
    end = start
    for component in range(3):
        nxt = _find_version_number_end_index(s, end, True, digit_runs)
        if nxt == end:
            return start
        end = nxt
        if component < 2:
            if _at(s, end) != '.':
                return start
            end += 1
    prerelease_end = _find_prerelease_end_index(s, end, True, digit_runs)
    return _find_build_end_index(s, prerelease_end)


def _find_partial_version_component_end_index(s, start, digit_runs):
    if _is_digit(_at(s, start)):
        return _find_version_number_end_index(s, start, False, digit_runs)
    return start + 1 if _is_version_start(_at(s, start)) else start


def _find_partial_version_end_index(s, start, digit_runs):
    end = _find_partial_version_component_end_index(s, start, digit_runs)
    for _ in range(2):
        if _at(s, end) != '.':
            return end
        nxt = _find_partial_version_component_end_index(s, end + 1, digit_runs)
        if nxt == end + 1:
            return end
        end = nxt
    prerelease_end = _find_prerelease_end_index(s, end, False, digit_runs)
    return _find_build_end_index(s, prerelease_end)


def _find_version_end_index(s, start, digit_runs):
    full_version_end = _find_loose_full_version_end_index(s, start, digit_runs)
    if full_version_end != start:
        return full_version_end
    return _find_partial_version_end_index(s, start, digit_runs)


def _find_removable_whitespace_index(s, match_start):
    position = match_start
    if _is_whitespace(_at(s, position)):
        position += 1
    if _at(s, position) in ('<', '>'):
        position += 1
    if _at(s, position) == '=':
        position += 1
    return position if _is_whitespace(_at(s, position)) else -1


def _trim_comparator_whitespace(s):
    result = []
    copy_from = 0
    cursor = 0
    digit_runs = [-1, -1, -1, -1]
    while cursor < len(s):
        match_start = cursor
        ch = s[cursor]
        if ch in ('<', '>'):
            cursor += 1
        elif not _is_version_prefix(ch) and not _is_version_start(ch):
            cursor += 1
            continue
        # Consume a v/=/whitespace run once, even when no version follows it.
        while cursor < len(s) and _is_version_prefix(s[cursor]):
            cursor += 1
        if not _is_version_start(_at(s, cursor)):
            continue
        whitespace_position = _find_removable_whitespace_index(s, match_start)
        if whitespace_position != -1:
            result.append(s[copy_from:whitespace_position])
            copy_from = whitespace_position + 1
        # Skip the entire match, so a prerelease's trailing v cannot be
        # reconsidered as the prefix of another version.
        cursor = _find_version_end_index(s, cursor, digit_runs)
    result.append(s[copy_from:])
    return ''.join(result)


# --------------------------------------------------------------------------
# Ranges (lib/ranges/range.js constructor + parseRange, strict mode).
# --------------------------------------------------------------------------

class _Range(object):
    __slots__ = ('raw', 'set')

    def __init__(self, range_str):
        if not isinstance(range_str, str):
            raise _InvalidRange('Invalid range. Must be a string.')
        # First reduce all whitespace as much as possible.
        self.raw = _WS_RUN_RE.sub(' ', _js_trim(range_str))
        self.set = []
        for part in self.raw.split('||'):
            comparators = self._parse_range(_js_trim(part))
            if comparators:
                self.set.append(comparators)
        if not self.set:
            raise _InvalidRange('Invalid SemVer Range: %s' % self.raw)
        if len(self.set) > 1:
            # Throw out null sets; if any set is the any-set, keep only it.
            first = self.set[0]
            self.set = [c for c in self.set if not _is_null_set(c[0])]
            if not self.set:
                self.set = [first]
            elif len(self.set) > 1:
                for c in self.set:
                    if len(c) == 1 and _is_any(c[0]):
                        self.set = [c]
                        break

    def _parse_range(self, range_str):
        # Strip build metadata so it can't bleed into the version.
        range_str = BUILD_RE.sub('', range_str)
        # `1.2.3 - 1.2.4` => `>=1.2.3 <=1.2.4`
        hyphen = HYPHEN_RE.fullmatch(range_str)
        if hyphen:
            range_str = _hyphen_replace(hyphen)
        # `> 1.2.3 < 1.2.5` => `>1.2.3 <1.2.5`
        range_str = _trim_comparator_whitespace(range_str)
        # `~ 1.2.3` => `~1.2.3`
        range_str = TILDETRIM_RE.sub(r'\1~', range_str)
        # `^ 1.2.3` => `^1.2.3`
        range_str = CARETTRIM_RE.sub(r'\1^', range_str)
        # At this point the range is completely trimmed and ready to be
        # split into comparators.
        joined = ' '.join(_parse_comparator(token)
                          for token in range_str.split(' '))
        range_list = [_replace_gte0(comp) for comp in _WS_RUN_RE.split(joined)]
        range_map = {}
        for comp in range_list:
            comparator = _Comparator(comp)
            # If any comparator is the null set, the set is just the null set.
            if _is_null_set(comparator):
                return [comparator]
            range_map[comparator.value] = comparator
        if len(range_map) > 1 and '' in range_map:
            del range_map['']
        return list(range_map.values())

    def test(self, version):
        if not version:
            return False
        if isinstance(version, str):
            try:
                version = _SemVer(version)
            except _SemverError:
                return False
        # If ANY of the sets matches ALL of its comparators, then pass.
        for comparators in self.set:
            if _test_set(comparators, version):
                return True
        return False


def _test_set(comparators, version):
    for comparator in comparators:
        if not comparator.test(version):
            return False
    if version.prerelease:
        # A version with a prerelease can only satisfy the set if some
        # comparator in the set has a prerelease with the same
        # [major, minor, patch] tuple.  For example, `^1.2.3-beta.2`
        # includes `1.2.3-beta.3`, but `1.2.4-alpha.notready` is excluded.
        for comparator in comparators:
            if comparator.semver is ANY:
                continue
            if comparator.semver.prerelease:
                allowed = comparator.semver
                if (allowed.major == version.major
                        and allowed.minor == version.minor
                        and allowed.patch == version.patch):
                    return True
        # Version has a -pre, but it's not one of the ones we like.
        return False
    return True


# --------------------------------------------------------------------------
# Public API.
# --------------------------------------------------------------------------

def satisfies(version, range_str):
    """Return True if `version` is in `range_str` (node-semver default opts).

    An invalid version or range returns False, never raises.
    """
    try:
        parsed = _Range(range_str)
    except Exception:
        return False
    return bool(parsed.test(version))


def compare(a, b):
    """Return -1, 0 or 1 comparing versions a and b (node-semver compare).

    Raises ValueError for an invalid version.
    """
    return _SemVer(a).compare(_SemVer(b))
