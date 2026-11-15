"""Duration strings: parse to / format from whole milliseconds.

See TASK.md for the grammar. Standard library only.
"""

import re

_MS_PER_UNIT = {
    "d": 86_400_000,
    "h": 3_600_000,
    "m": 60_000,
    "s": 1_000,
    "ms": 1,
}
_UNITS = ("d", "h", "m", "s", "ms")

# One component: digits, optional fraction, then a unit. "ms" must come
# before "m" and "s" in the alternation so "1ms" is not read as "1m".
_COMPONENT = re.compile(r"([0-9]+)(?:\.([0-9]+))?(ms|d|h|m|s)")


def _digits_to_int(digits):
    """Convert an ASCII digit string of any length to an exact int.

    Chunked instead of ``int(digits)`` so results stay exact for inputs
    longer than Python's int<->str conversion limit (4300 digits on 3.11+).
    """
    value = 0
    for i in range(0, len(digits), 9):
        chunk = digits[i:i + 9]
        value = value * 10 ** len(chunk) + int(chunk)
    return value


def _int_to_digits(value):
    """Convert a non-negative int of any size to an ASCII digit string."""
    if value == 0:
        return "0"
    base = 10 ** 9
    chunks = []
    while value:
        value, rem = divmod(value, base)
        chunks.append(rem)
    out = [str(chunks[-1])]
    for rem in reversed(chunks[:-1]):
        out.append(str(rem).zfill(9))
    return "".join(out)


def parse_duration(text):
    """Parse a duration string and return whole milliseconds."""
    if not isinstance(text, str):
        raise TypeError("duration text must be a str")

    text = text.strip(" ")  # leading/trailing ASCII spaces only
    if not text:
        raise ValueError("empty duration: %r" % text)

    components = []
    order = -1  # rank of the previous unit; strictly increasing required
    pos = 0
    while pos < len(text):
        match = _COMPONENT.match(text, pos)
        if match is None:
            raise ValueError("invalid duration: %r" % text)
        digits, fraction, unit = match.groups()
        rank = _UNITS.index(unit)
        if rank <= order:
            raise ValueError(
                "units must be in descending order, each at most once: %r" % text)
        order = rank
        components.append((digits, fraction, unit))
        pos = match.end()

    total = 0
    last = len(components) - 1
    for i, (digits, fraction, unit) in enumerate(components):
        unit_ms = _MS_PER_UNIT[unit]
        total += _digits_to_int(digits) * unit_ms
        if fraction is not None:
            if i != last:
                raise ValueError(
                    "fraction only allowed on the last component: %r" % text)
            scale = 10 ** len(fraction)
            frac_ms = unit_ms * _digits_to_int(fraction)
            if frac_ms % scale:
                raise ValueError(
                    "not a whole number of milliseconds: %r" % text)
            total += frac_ms // scale
    return total


def format_duration(ms):
    """Format whole milliseconds as the canonical duration string."""
    if isinstance(ms, bool) or not isinstance(ms, int):
        raise TypeError("ms must be an int (not bool or another type)")
    if ms < 0:
        raise ValueError("ms must be non-negative")

    parts = []
    for unit in _UNITS:
        count, ms = divmod(ms, _MS_PER_UNIT[unit])
        if count:
            parts.append(_int_to_digits(count) + unit)
    return "".join(parts) if parts else "0s"
