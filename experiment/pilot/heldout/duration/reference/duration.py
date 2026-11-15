import re

_UNITS = [("d", 86400000), ("h", 3600000), ("m", 60000), ("s", 1000), ("ms", 1)]
_SIZE = dict(_UNITS)
_ORDER = [u for u, _ in _UNITS]
_COMPONENT = re.compile(r"([0-9]+)(?:\.([0-9]+))?(ms|d|h|m|s)")


def parse_duration(text):
    if not isinstance(text, str):
        raise TypeError("text must be a str")
    text = text.strip(" ")
    pos, last, total, seen_fraction = 0, -1, 0, False
    if not text:
        raise ValueError("empty duration")
    while pos < len(text):
        match = _COMPONENT.match(text, pos)
        if not match or seen_fraction:
            raise ValueError("invalid duration")
        whole, fraction, unit = match.groups()
        index = _ORDER.index(unit)
        if index <= last:
            raise ValueError("units out of order")
        last = index
        total += int(whole) * _SIZE[unit]
        if fraction is not None:
            seen_fraction = True
            value, rest = divmod(int(fraction) * _SIZE[unit], 10 ** len(fraction))
            if rest:
                raise ValueError("not a whole number of milliseconds")
            total += value
        pos = match.end()
    return total


def format_duration(ms):
    if isinstance(ms, bool) or not isinstance(ms, int):
        raise TypeError("ms must be an int")
    if ms < 0:
        raise ValueError("ms must not be negative")
    if ms == 0:
        return "0s"
    parts = []
    for unit, size in _UNITS:
        count, ms = divmod(ms, size)
        if count:
            parts.append("%d%s" % (count, unit))
    return "".join(parts)
