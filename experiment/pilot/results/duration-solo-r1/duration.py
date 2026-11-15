"""Duration strings: parse text like ``1h30m`` to whole milliseconds and back.

See TASK.md for the exact grammar. Python standard library only.
"""

import re

_UNIT_MS = {"d": 86_400_000, "h": 3_600_000, "m": 60_000, "s": 1_000, "ms": 1}
# Largest unit first; a component's unit must rank strictly above the previous
# one, so each unit appears at most once.
_UNIT_ORDER = {"d": 0, "h": 1, "m": 2, "s": 3, "ms": 4}

# One component: ASCII digits, an optional fraction, then a unit. ``ms`` must
# be listed before ``m`` so it wins the alternation. Fractional parts are only
# accepted on the last component, which the scan loop enforces separately.
_COMPONENT = re.compile(r"([0-9]+)(?:\.([0-9]+))?(ms|[dhms])")


def parse_duration(text):
    """Parse a duration string and return whole milliseconds.

    Raises TypeError for non-str input and ValueError for text that does not
    follow the grammar.
    """
    if not isinstance(text, str):
        raise TypeError("duration text must be a str")

    # Only ASCII spaces are trimmed; anything else left over (tabs, newlines,
    # other whitespace, garbage characters) makes the component scan fail.
    s = text.strip(" ")
    if not s:
        raise ValueError("empty duration")

    total = 0
    prev_order = -1
    pos = 0
    while pos < len(s):
        match = _COMPONENT.match(s, pos)
        if match is None:
            raise ValueError(f"invalid duration component at position {pos}: {text!r}")
        digits, frac, unit = match.group(1), match.group(2), match.group(3)

        order = _UNIT_ORDER[unit]
        if order <= prev_order:
            raise ValueError(f"units out of order in {text!r}")
        prev_order = order

        value = int(digits) * _UNIT_MS[unit]
        if frac is not None:
            if match.end() != len(s):
                raise ValueError(f"fraction is only allowed on the last component: {text!r}")
            # frac / 10**len(frac) of one unit must be a whole number of ms.
            denominator = 10 ** len(frac)
            scaled = int(frac) * _UNIT_MS[unit]
            whole, remainder = divmod(scaled, denominator)
            if remainder:
                raise ValueError(f"not a whole number of milliseconds: {text!r}")
            value += whole
        total += value
        pos = match.end()
    return total


def format_duration(ms):
    """Format whole milliseconds in canonical form (e.g. 90000 -> "1m30s").

    Raises TypeError for non-int (including bool) input and ValueError for
    negative values.
    """
    if isinstance(ms, bool) or not isinstance(ms, int):
        raise TypeError("ms must be an int")
    if ms < 0:
        raise ValueError("ms must not be negative")
    if ms == 0:
        return "0s"

    parts = []
    remaining = ms
    for unit in ("d", "h", "m", "s", "ms"):
        count, remaining = divmod(remaining, _UNIT_MS[unit])
        if count:
            parts.append(f"{count}{unit}")
    return "".join(parts)
