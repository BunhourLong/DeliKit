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
    """Return `weight` as an exact Fraction, rejecting invalid weights."""
    # bool is an int subclass but not an accepted weight type.
    if isinstance(weight, bool):
        raise ValueError("weight must be a number")
    if not isinstance(weight, (int, float, Decimal, Fraction)):
        raise ValueError("weight must be a number")
    if isinstance(weight, Decimal):
        if not weight.is_finite():
            raise ValueError("weight must be finite")
    elif isinstance(weight, float):
        if not math.isfinite(weight):
            raise ValueError("weight must be finite")
    if weight < 0:
        raise ValueError("weight must be non-negative")
    # Fraction keeps int/float/Decimal/Fraction exact, so the same input
    # always gives the same split.
    return Fraction(weight)


def split(total_cents, weights):
    """Split a total between payers in proportion to their weights.

    Earlier payers take the odd cents, like `split_evenly`.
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
    shares = [total_cents * weight / total_weight for weight in exact]
    parts = [math.floor(share) for share in shares]
    # Hand out the cents left over below the exact shares, one to each payer
    # with the largest fractional remainder. Zero-weight payers pay nothing.
    leftover = total_cents - sum(parts)
    order = sorted(
        (i for i, weight in enumerate(exact) if weight > 0),
        key=lambda i: (shares[i] - parts[i], -i),
        reverse=True,
    )
    for i in order[:leftover]:
        parts[i] += 1
    return parts
