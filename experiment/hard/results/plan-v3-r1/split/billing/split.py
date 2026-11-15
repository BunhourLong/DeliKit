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
    """Validate one weight and return it as an exact Fraction."""
    if isinstance(weight, bool):
        raise ValueError("each weight must be an int, float, Decimal or Fraction")
    if isinstance(weight, int):
        return Fraction(weight)
    if isinstance(weight, float):
        if not math.isfinite(weight):
            raise ValueError("each weight must be a finite number")
        return Fraction(weight)
    if isinstance(weight, Decimal):
        if not weight.is_finite():
            raise ValueError("each weight must be a finite number")
        return Fraction(weight)
    if isinstance(weight, Fraction):
        return weight
    raise ValueError("each weight must be an int, float, Decimal or Fraction")


def split(total_cents, weights):
    """Split `total_cents` between payers in proportion to `weights`.

    Returns a list of integer cents, one per payer, in the same order as
    `weights`. The parts add up to `total_cents` exactly, no payer is a whole
    cent away from their exact proportional share, and a zero weight pays
    nothing. Raises ValueError for a non-integer total, no weights, a negative
    or non-finite weight, or weights that are all zero.
    """
    if isinstance(total_cents, bool) or not isinstance(total_cents, int):
        raise ValueError("total_cents must be an integer")
    if not isinstance(weights, (list, tuple)):
        raise ValueError("weights must be a list or tuple")
    if len(weights) < 1:
        raise ValueError("at least one weight is required")
    exact_weights = [_exact_weight(w) for w in weights]
    for w in exact_weights:
        if w < 0:
            raise ValueError("each weight must be non-negative")
    total_weight = sum(exact_weights)
    if total_weight == 0:
        raise ValueError("at least one weight must be positive")

    exacts = [Fraction(total_cents) * w / total_weight for w in exact_weights]
    floors = [math.floor(e) for e in exacts]
    fracs = [e - f for e, f in zip(exacts, floors)]
    parts = list(floors)
    extra = total_cents - sum(floors)
    by_remainder = sorted(range(len(parts)), key=lambda i: (-fracs[i], i))
    for i in by_remainder[:extra]:
        parts[i] += 1
    return parts
