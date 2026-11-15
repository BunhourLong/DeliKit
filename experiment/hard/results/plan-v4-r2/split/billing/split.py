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


def _weight_fraction(weight):
    """Convert one weight to an exact non-negative Fraction, or raise ValueError."""
    if isinstance(weight, bool):
        # bool is an int subclass but is not a sensible weight.
        raise ValueError("weights must be int, float, Decimal or Fraction, not bool")
    if isinstance(weight, int):
        return Fraction(weight)
    if isinstance(weight, float):
        if not math.isfinite(weight):
            raise ValueError("weights must be finite numbers")
        return Fraction(weight)
    if isinstance(weight, Decimal):
        if not weight.is_finite():
            raise ValueError("weights must be finite numbers")
        return Fraction(weight)
    if isinstance(weight, Fraction):
        return weight
    raise ValueError("weights must be int, float, Decimal or Fraction")


def split(total_cents, weights):
    """Split a total between payers in proportion to their weights.

    `total_cents` is an integer number of cents (credit notes are negative);
    `weights` is a list or tuple with one non-negative weight per payer, each
    an int, float, Decimal or Fraction. Returns a list of integer cents, one
    per payer, in the same order.

    The parts sum to `total_cents` exactly. Each part is less than a whole
    cent away from the payer's exact proportional share (largest-remainder
    rounding, ties broken by payer index). A payer with weight zero pays
    nothing. Equal weights give exactly what `split_evenly` gives.

    Raises ValueError for a non-integer total, no weights, a weight that is
    negative, not a finite number, or not one of the accepted types, or
    weights that are all zero.
    """
    if isinstance(total_cents, bool) or not isinstance(total_cents, int):
        raise ValueError("total_cents must be an integer")
    if not isinstance(weights, (list, tuple)):
        raise ValueError("weights must be a list or tuple")
    if not weights:
        raise ValueError("at least one weight is required")
    exact_weights = []
    for weight in weights:
        fraction = _weight_fraction(weight)
        if fraction < 0:
            raise ValueError("weights must be non-negative")
        exact_weights.append(fraction)
    total_weight = sum(exact_weights)
    if total_weight == 0:
        raise ValueError("at least one weight must be positive")

    shares = [Fraction(total_cents) * weight / total_weight for weight in exact_weights]
    floors = [share.numerator // share.denominator for share in shares]
    remainder = total_cents - sum(floors)
    # Largest-remainder: hand the leftover cents to the payers whose exact
    # shares have the largest fractional parts, ties broken by index. The
    # remainder is always in range(len(floors)), so no payer gets more than
    # one extra cent, and payers with an exact share of 0 (fractional part 0)
    # are never picked.
    order = sorted(range(len(floors)), key=lambda i: (-(shares[i] - floors[i]), i))
    parts = list(floors)
    for index in order[:remainder]:
        parts[index] += 1
    return parts
