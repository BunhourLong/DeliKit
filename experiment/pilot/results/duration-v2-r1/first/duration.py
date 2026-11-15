_UNIT_MS = {"d": 86400000, "h": 3600000, "m": 60000, "s": 1000, "ms": 1}
_UNIT_RANK = {"d": 1, "h": 2, "m": 3, "s": 4, "ms": 5}
_DIGITS = frozenset("0123456789")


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
        num = int(s[i:j])
        # Optional fraction (only on the last component).
        scale = 1
        if j < n and s[j] == ".":
            j += 1
            start = j
            while j < n and s[j] in _DIGITS:
                j += 1
            if j == start:
                raise ValueError("fraction needs digits after '.' in %r" % text)
            num = num * 10 ** (j - start) + int(s[start:j])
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
            parts.append(str(value) + unit)
    return "".join(parts) if parts else "0s"
