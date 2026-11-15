from .money import format_cents
from .split import split, split_evenly


def shares_report(total_cents, names, weights=None):
    """One line per payer: 'name: amount'. Split by weights when given."""
    if weights is not None and len(weights) != len(names):
        raise ValueError("exactly one weight per name is required")
    if weights is None:
        parts = split_evenly(total_cents, len(names))
    else:
        parts = split(total_cents, weights)
    return "\n".join("%s: %s" % (name, format_cents(part)) for name, part in zip(names, parts))
