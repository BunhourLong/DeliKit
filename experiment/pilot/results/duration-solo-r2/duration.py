"""Parse and format duration strings as whole numbers of milliseconds."""

import re

# Units, largest first, with their size in milliseconds.
_UNIT_MS = (
    ("d", 86_400_000),
    ("h", 3_600_000),
    ("m", 60_000),
    ("s", 1_000),
    ("ms", 1),
)

# One component per unit, in strictly descending unit order. Each component is
# one or more ASCII digits optionally followed by a fraction (a dot and one or
# more ASCII digits). `fullmatch` enforces that the components are contiguous
# and that each unit appears at most once, in descending order.
_COMPONENT_RE = re.compile(
    r"(?:([0-9]+)(?:\.([0-9]+))?d)?"
    r"(?:([0-9]+)(?:\.([0-9]+))?h)?"
    r"(?:([0-9]+)(?:\.([0-9]+))?m)?"
    r"(?:([0-9]+)(?:\.([0-9]+))?s)?"
    r"(?:([0-9]+)(?:\.([0-9]+))?ms)?"
)


def parse_duration(text):
    """Return the duration in ``text`` as a whole number of milliseconds."""
    if not isinstance(text, str):
        raise TypeError("duration text must be a str")
    stripped = text.strip(" ")
    if any(char.isspace() for char in stripped):
        raise ValueError(f"invalid duration: {text!r}")
    match = _COMPONENT_RE.fullmatch(stripped)
    if match is None:
        raise ValueError(f"invalid duration: {text!r}")
    groups = match.groups()
    # Per unit, in _UNIT_MS order: (integer digits, fraction digits or None).
    parts = [(groups[2 * i], groups[2 * i + 1]) for i in range(len(_UNIT_MS))]
    if all(number is None for number, _ in parts):
        raise ValueError(f"invalid duration: {text!r}")
    total = 0
    for index, (_, size) in enumerate(_UNIT_MS):
        number, fraction = parts[index]
        if number is None:
            continue
        total += size * int(number)
        if fraction is None:
            continue
        # Only the last component may carry the fraction.
        if any(group is not None for group in groups[2 * (index + 1):]):
            raise ValueError(f"invalid duration: {text!r}")
        scale = 10 ** len(fraction)
        if (size * int(fraction)) % scale:
            raise ValueError(f"invalid duration: {text!r}")
        total += size * int(fraction) // scale
    return total


def format_duration(ms):
    """Return the canonical duration string for ``ms`` milliseconds."""
    if isinstance(ms, bool) or not isinstance(ms, int):
        raise TypeError("ms must be an int, not a bool")
    if ms < 0:
        raise ValueError("ms must be non-negative")
    counts = []
    for _, size in _UNIT_MS:
        counts.append(ms // size)
        ms %= size
    text = "".join(
        f"{count}{unit}"
        for (unit, _), count in zip(_UNIT_MS, counts)
        if count
    )
    return text or "0s"
