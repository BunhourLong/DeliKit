"""Parse and format durations as whole milliseconds.

Grammar (per TASK rules): after trimming ASCII spaces, one or more
components ``<digits>[.<digits>]<unit>`` in strictly descending unit
order (d, h, m, s, ms), where only the last component may carry a
fraction, and the total must be a whole number of milliseconds.

All arithmetic is integer arithmetic on Python's arbitrary-precision
ints, so results are exact for input of any length.
"""

_DIGITS = "0123456789"
_UNIT_LETTERS = "dhms"

# Units, largest first, with their size in milliseconds.
_UNITS = (
    ("d", 86_400_000),
    ("h", 3_600_000),
    ("m", 60_000),
    ("s", 1_000),
    ("ms", 1),
)
_UNIT_MS = dict(_UNITS)
_UNIT_INDEX = {name: index for index, (name, _) in enumerate(_UNITS)}


def parse_duration(text):
    """Parse a duration string and return whole milliseconds (int)."""
    if not isinstance(text, str):
        raise TypeError("duration text must be a str")

    text = text.strip(" ")
    if not text:
        raise ValueError("empty duration")

    tokens = []
    i = 0
    n = len(text)
    while i < n:
        # Integer part: one or more ASCII digits.
        start = i
        while i < n and text[i] in _DIGITS:
            i += 1
        if i == start:
            raise ValueError(f"expected digits at position {start}")
        int_part = text[start:i]

        # Optional fraction: '.' followed by one or more ASCII digits.
        frac_part = None
        if i < n and text[i] == ".":
            i += 1
            frac_start = i
            while i < n and text[i] in _DIGITS:
                i += 1
            if i == frac_start:
                raise ValueError("fraction must have at least one digit")
            frac_part = text[frac_start:i]

        # Unit: the maximal run of unit letters; must be exactly one unit.
        unit_start = i
        while i < n and text[i] in _UNIT_LETTERS:
            i += 1
        unit = text[unit_start:i]
        if unit not in _UNIT_INDEX:
            raise ValueError(f"unknown unit {unit!r}")

        tokens.append((int_part, frac_part, unit))

    # Strictly descending units, each at most once.
    prev_index = -1
    for _, _, unit in tokens:
        index = _UNIT_INDEX[unit]
        if index <= prev_index:
            raise ValueError("units must appear in strictly descending order")
        prev_index = index

    # Only the last component may have a fraction.
    for _, frac_part, _ in tokens[:-1]:
        if frac_part is not None:
            raise ValueError("only the last component may have a fraction")

    total = 0
    for int_part, frac_part, unit in tokens:
        unit_ms = _UNIT_MS[unit]
        if frac_part is None:
            total += int(int_part) * unit_ms
        else:
            numerator = int(int_part + frac_part) * unit_ms
            denominator = 10 ** len(frac_part)
            if numerator % denominator:
                raise ValueError("not a whole number of milliseconds")
            total += numerator // denominator
    return total


def format_duration(ms):
    """Format whole milliseconds as the canonical duration string."""
    if isinstance(ms, bool) or not isinstance(ms, int):
        raise TypeError("ms must be an int, not a bool or other type")
    if ms < 0:
        raise ValueError("ms must be non-negative")

    parts = []
    remaining = ms
    for name, size in _UNITS:
        count, remaining = divmod(remaining, size)
        if count:
            parts.append(f"{count}{name}")
    return "".join(parts) if parts else "0s"
