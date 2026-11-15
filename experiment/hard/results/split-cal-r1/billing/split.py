import math
from decimal import Decimal
from fractions import Fraction

_WEIGHT_TYPES = (int, float, Decimal, Fraction)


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
    if isinstance(weight, bool) or not isinstance(weight, _WEIGHT_TYPES):
        raise ValueError("weights must be int, float, Decimal or Fraction")
    if isinstance(weight, float) and not math.isfinite(weight):
        raise ValueError("weights must be finite numbers")
    if isinstance(weight, Decimal) and not weight.is_finite():
        raise ValueError("weights must be finite numbers")
    if weight < 0:
        raise ValueError("weights must be non-negative")
    return Fraction(weight)


def split(total_cents, weights):
    """Split `total_cents` between payers in proportion to `weights`.

    `weights` holds one non-negative number per payer. Returns integer
    cents, one per payer in the same order, that add up to `total_cents`
    exactly. Every payer stays strictly within one cent of their exact
    proportional share; zero-weight payers pay nothing. Equal weights
    reproduce `split_evenly`; ties in the rounding go to earlier payers.
    """
    if isinstance(total_cents, bool) or not isinstance(total_cents, int):
        raise ValueError("total_cents must be an integer")
    if not isinstance(weights, (list, tuple)):
        raise ValueError("weights must be a list or tuple")
    if not weights:
        raise ValueError("at least one weight is required")
    exact = [_exact_weight(weight) for weight in weights]
    total_weight = sum(exact)
    if total_weight == 0:
        raise ValueError("at least one weight must be positive")

    shares = [Fraction(total_cents) * weight / total_weight for weight in exact]
    parts = [math.floor(share) for share in shares]
    # The leftover cents go to the payers with the largest fractional
    # parts. Zero-weight payers have fraction 0 and are never picked,
    # so they always pay exactly 0.
    remaining = total_cents - sum(parts)
    order = sorted(range(len(shares)), key=lambda i: (parts[i] - shares[i], i))
    for i in order[:remaining]:
        parts[i] += 1
    return parts
