"""Splitting a bill between payers by weight."""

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
        raise ValueError("weight must be a number, not a bool")
    if isinstance(weight, Fraction):
        value = weight
    elif isinstance(weight, int):
        value = Fraction(weight)
    elif isinstance(weight, Decimal):
        if not weight.is_finite():
            raise ValueError("weight must be a finite number")
        value = Fraction(weight)
    elif isinstance(weight, float):
        if not math.isfinite(weight):
            raise ValueError("weight must be a finite number")
        value = Fraction(weight)
    else:
        raise ValueError("weight must be an int, float, Decimal or Fraction")
    if value < 0:
        raise ValueError("weight must not be negative")
    return value


def split(total_cents, weights):
    """Split `total_cents` between payers in proportion to `weights`.

    Weights are non-negative ints, floats, Decimals or Fractions, one per
    payer. The returned integer cents add up to `total_cents` exactly, no
    payer is ever a whole cent away from their exact proportional share, and
    a payer with weight zero pays nothing. Raises ValueError for a total
    that is not an integer, for missing, non-finite, negative or all-zero
    weights.
    """
    if isinstance(total_cents, bool) or not isinstance(total_cents, int):
        raise ValueError("total_cents must be an integer")
    if not isinstance(weights, (list, tuple)) or not weights:
        raise ValueError("weights must be a non-empty list or tuple")

    exact = [_exact_weight(weight) for weight in weights]
    total_weight = sum(exact)
    if total_weight == 0:
        raise ValueError("weights must not all be zero")

    parts = []
    remainders = []
    floored = 0
    exact_total = Fraction(total_cents)
    for index, weight in enumerate(exact):
        share = exact_total * weight / total_weight
        whole = math.floor(share)
        parts.append(whole)
        floored += whole
        remainders.append((share - whole, index))

    # Hand out the cents lost to flooring, largest remainder first; ties go
    # to the earlier payer, which makes equal weights match `split_evenly`.
    remaining = total_cents - floored
    remainders.sort(key=lambda item: (-item[0], item[1]))
    for _, index in remainders[:remaining]:
        parts[index] += 1
    return parts
