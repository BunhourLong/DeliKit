from .money import format_cents
from .split import split_evenly


def shares_report(total_cents, names):
    """One line per payer: 'name: amount'."""
    parts = split_evenly(total_cents, len(names))
    return "\n".join("%s: %s" % (name, format_cents(part)) for name, part in zip(names, parts))
