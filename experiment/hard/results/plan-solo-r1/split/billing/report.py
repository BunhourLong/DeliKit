from .money import format_cents
from .split import split, split_evenly


def shares_report(total_cents, names, weights=None):
    """One line per payer: 'name: amount'. With `weights`, one per name,
    the split follows the weights instead of being even."""
    if weights is None:
        parts = split_evenly(total_cents, len(names))
    else:
        if not isinstance(weights, (list, tuple)) or len(weights) != len(names):
            raise ValueError("exactly one weight per name is required")
        parts = split(total_cents, weights)
    return "\n".join("%s: %s" % (name, format_cents(part)) for name, part in zip(names, parts))
