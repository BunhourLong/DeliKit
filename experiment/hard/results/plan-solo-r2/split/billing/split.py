"""Split invoices between payers."""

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
    """Split a total between payers in proportion to `weights`.

    Weights may be non-negative int, float, Decimal or Fraction values.  The
    parts are integer cents that add up to `total_cents` exactly, each part
    is less than one cent away from the payer's exact proportional share,
    zero weights pay nothing, equal weights reproduce `split_evenly`, and
    the same input always produces the same result.
    """
    if isinstance(total_cents, bool) or not isinstance(total_cents, int):
        raise ValueError("total_cents must be an integer")
    if not isinstance(weights, (list, tuple)):
        raise ValueError("weights must be a list or a tuple")
    if not weights:
        raise ValueError("at least one weight is required")
    exact_weights = [_as_fraction(weight) for weight in weights]
    total_weight = sum(exact_weights)
    if total_weight == 0:
        raise ValueError("at least one weight must be positive")

    # Work with exact rational shares so results are deterministic.
    exact_shares = [Fraction(total_cents) * w / total_weight for w in exact_weights]
    parts = [math.floor(share) for share in exact_shares]
    # Hand the leftover cents (total minus the floors) to the payers with
    # the largest fractional parts, ties broken by payer order.  There are
    # always fewer leftovers than payers with a fractional part, so every
    # payer stays within a cent of their exact share.
    remainder = total_cents - sum(parts)
    order = sorted(
        range(len(parts)),
        key=lambda index: (-(exact_shares[index] - parts[index]), index))
    for index in order[:remainder]:
        parts[index] += 1
    return parts


def _as_fraction(weight):
    """Exact rational value of one weight; raises ValueError for bad weights."""
    if isinstance(weight, bool):
        raise ValueError("weights must be int, float, Decimal or Fraction")
    if isinstance(weight, (int, Fraction)):
        value = Fraction(weight)
    elif isinstance(weight, float):
        if not math.isfinite(weight):
            raise ValueError("weights must be finite numbers")
        value = Fraction(weight)
    elif isinstance(weight, Decimal):
        if not weight.is_finite():
            raise ValueError("weights must be finite numbers")
        value = Fraction(weight)
    else:
        raise ValueError("weights must be int, float, Decimal or Fraction")
    if value < 0:
        raise ValueError("weights must be non-negative")
    return value
