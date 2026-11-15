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


def split(total_cents, weights):
    """Split a total among payers proportionally to weights.

    Each payer gets their exact proportional share floored to whole cents;
    the leftover cents go to the payers with the largest fractional
    remainders, ties broken by smaller index. With equal weights this is
    exactly what split_evenly does, for both signs.
    """
    if isinstance(total_cents, bool) or not isinstance(total_cents, int):
        raise ValueError("total_cents must be an integer")
    if not isinstance(weights, (list, tuple)):
        raise ValueError("weights must be a list or tuple")
    if not weights:
        raise ValueError("weights must not be empty")
    exact = []
    for weight in weights:
        if isinstance(weight, bool) or not isinstance(weight, (int, float, Decimal, Fraction)):
            raise ValueError("each weight must be an int, float, Decimal or Fraction")
        # Check finiteness before any comparison: `w < 0` on a float NaN is
        # silently False and on a Decimal NaN raises decimal.InvalidOperation.
        if isinstance(weight, float) and not math.isfinite(weight):
            raise ValueError("weights must be finite numbers")
        if isinstance(weight, Decimal) and not weight.is_finite():
            raise ValueError("weights must be finite numbers")
        exact_weight = Fraction(weight)
        if exact_weight < 0:
            raise ValueError("weights must be non-negative")
        exact.append(exact_weight)
    total_weight = sum(exact, Fraction(0))
    if total_weight == 0:
        raise ValueError("weights must not all be zero")
    shares = [Fraction(total_cents) * weight / total_weight for weight in exact]
    parts = [share.numerator // share.denominator for share in shares]
    leftover = total_cents - sum(parts)  # 0 <= leftover < len(parts), exactly
    # Give each leftover cent to a payer with the largest fractional
    # remainder; ties go to the smaller index.
    order = sorted(range(len(parts)), key=lambda i: (parts[i] - shares[i], i))
    for i in order[:leftover]:
        parts[i] += 1
    return parts
