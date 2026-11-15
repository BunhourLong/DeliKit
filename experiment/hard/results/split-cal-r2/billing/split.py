import math
from decimal import Decimal
from fractions import Fraction


def split_evenly(total_cents, count):
    """Split a total between `count` payers. Earlier payers take the odd cents."""
    if isinstance(total_cents, bool) or not isinstance(total_cents, int):
        raise ValueError("total_cents must be an integer")
    if isinstance(count, bool) or not isinstance(count, int) or count < 1:
        raise ValueError("count must be a positive integer")
    base, extra = divmod(total_cents, count)
    return [base + 1] * extra + [base] * (count - extra)


def _exact_weight(weight):
    """Convert one weight to an exact Fraction, raising ValueError if invalid."""
    if isinstance(weight, bool):
        raise ValueError("weights must be numbers, not bool")
    if isinstance(weight, int):
        return Fraction(weight)
    if isinstance(weight, Decimal):
        if not weight.is_finite():
            raise ValueError("weights must be finite numbers")
        return Fraction(weight)
    if isinstance(weight, Fraction):
        return weight
    if isinstance(weight, float):
        if not math.isfinite(weight):
            raise ValueError("weights must be finite numbers")
        return Fraction(weight)
    raise ValueError("weights must be int, float, Decimal or Fraction")


def split(total_cents, weights):
    """Split a total between payers in proportion to `weights`.

    Returns integer cents per payer, in order. Parts add up to `total_cents`
    exactly and stay within one cent of each payer's exact proportional
    share. Payers with weight zero pay nothing.
    """
    if isinstance(total_cents, bool) or not isinstance(total_cents, int):
        raise ValueError("total_cents must be an integer")
    if not isinstance(weights, (list, tuple)):
        raise ValueError("weights must be a list or tuple")
    if not weights:
        raise ValueError("at least one weight is required")
    exact = []
    for weight in weights:
        w = _exact_weight(weight)
        if w < 0:
            raise ValueError("weights must be non-negative")
        exact.append(w)
    total_weight = sum(exact)
    if total_weight == 0:
        raise ValueError("at least one weight must be positive")

    total = Fraction(total_cents)
    parts = []
    remainders = []
    allocated = Fraction(0)
    for w in exact:
        share = total * w / total_weight
        base = math.floor(share)
        parts.append(base)
        remainders.append(share - base)
        allocated += base
    # sum(share) == total exactly, so the leftover cents equal the sum of the
    # fractional remainders: an integer in [0, len(parts) - 1].
    leftover = int(total - allocated)
    # Largest remainder first; ties go to earlier payers, matching
    # split_evenly's "earlier payers take the odd cents".
    order = sorted(range(len(parts)), key=lambda i: (-remainders[i], i))
    for i in order[:leftover]:
        parts[i] += 1
    return parts
