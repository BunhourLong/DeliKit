_UNIT_MS = {"d": 86400000, "h": 3600000, "m": 60000, "s": 1000, "ms": 1}
_UNIT_RANK = {"d": 1, "h": 2, "m": 3, "s": 4, "ms": 5}
_DIGITS = frozenset("0123456789")
# CPython >= 3.10.7 caps int<->str at 4300 digits; convert/render long digit
# runs in chunks of at most _CHUNK digits so any length stays exact.
_CHUNK = 1024


def _int_from_digits(digits):
    # ponytail: short strings take the plain int() path; the chunk loop only
    # runs for digit runs above _CHUNK (upgrade: drop it if the cap is removed).
    if len(digits) <= _CHUNK:
        return int(digits)
    num = 0
    for pos in range(0, len(digits), _CHUNK):
        chunk = digits[pos:pos + _CHUNK]
        num = num * 10 ** len(chunk) + int(chunk)
    return num


def _str_from_int(value):
    if value < 10 ** _CHUNK:
        return str(value)
    parts = []
    while value:
        value, rem = divmod(value, 10 ** _CHUNK)
        parts.append(str(rem).zfill(_CHUNK))
    # parts are little-endian; the top chunk must not be zero-padded.
    return "".join(reversed(parts)).lstrip("0")


def parse_duration(text):
    if not isinstance(text, str):
        raise TypeError("duration text must be str")

    s = text.strip(" ")
    if any(ch.isspace() for ch in s):
        raise ValueError("non-space whitespace not allowed: %r" % text)
    if not s:
        raise ValueError("empty duration: %r" % text)

    total = 0
    prev_rank = 0
    i = 0
    n = len(s)
    while i < n:
        # Number: one or more ASCII digits.
        j = i
        while j < n and s[j] in _DIGITS:
            j += 1
        if j == i:
            raise ValueError("component must start with a digit at %d in %r" % (i, text))
        num = _int_from_digits(s[i:j])
        # Optional fraction (only on the last component).
        scale = 1
        if j < n and s[j] == ".":
            j += 1
            start = j
            while j < n and s[j] in _DIGITS:
                j += 1
            if j == start:
                raise ValueError("fraction needs digits after '.' in %r" % text)
            num = num * 10 ** (j - start) + _int_from_digits(s[start:j])
            scale = 10 ** (j - start)
        # Unit: "ms" is one token; otherwise one of d/h/m/s.
        if s[j:j + 2] == "ms":
            unit = "ms"
            j += 2
        elif j < n and s[j] in _UNIT_MS:
            unit = s[j]
            j += 1
        else:
            raise ValueError("missing or unknown unit at %d in %r" % (j, text))
        # A fraction is only allowed on the last component.
        if scale != 1 and j < n:
            raise ValueError("fraction only allowed on last component in %r" % text)
        rank = _UNIT_RANK[unit]
        if rank <= prev_rank:
            raise ValueError("units must be strictly descending in %r" % text)
        value = num * _UNIT_MS[unit]
        if value % scale:
            raise ValueError("not a whole number of milliseconds in %r" % text)
        total += value // scale
        prev_rank = rank
        i = j
    return total


def format_duration(ms):
    if isinstance(ms, bool) or not isinstance(ms, int):
        raise TypeError("duration must be int, not %s" % type(ms).__name__)
    if ms < 0:
        raise ValueError("negative duration: %d" % ms)
    parts = []
    for unit, size in (("d", 86400000), ("h", 3600000), ("m", 60000),
                       ("s", 1000), ("ms", 1)):
        value, ms = divmod(ms, size)
        if value:
            parts.append(_str_from_int(value) + unit)
    return "".join(parts) if parts else "0s"
