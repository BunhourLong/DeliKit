def split_evenly(total_cents, count):
    """Split a total between `count` payers. Earlier payers take the odd cents."""
    if isinstance(total_cents, bool) or not isinstance(total_cents, int):
        raise ValueError("total_cents must be an integer")
    if isinstance(count, bool) or not isinstance(count, int) or count < 1:
        raise ValueError("count must be a positive integer")
    base, extra = divmod(total_cents, count)
    return [base + 1] * extra + [base] * (count - extra)


def split(total_cents, weights):
    """Split a total by weight. Largest remainders take the odd cents, earlier payers first."""
    import math
    from decimal import Decimal
    from fractions import Fraction
    if isinstance(total_cents, bool) or not isinstance(total_cents, int):
        raise ValueError("total_cents must be an integer")
    exact_weights = []
    for weight in weights:
        if isinstance(weight, bool) or not isinstance(weight, (int, float, Decimal, Fraction)):
            raise ValueError("a weight must be a number")
        if isinstance(weight, (float, Decimal)) and not math.isfinite(weight):
            raise ValueError("a weight must be finite")
        if weight < 0:
            raise ValueError("a weight must not be negative")
        exact_weights.append(Fraction(weight))
    whole = sum(exact_weights)
    if not whole:
        raise ValueError("at least one weight must be positive")
    exact = [total_cents * weight / whole for weight in exact_weights]
    parts = [math.floor(share) for share in exact]
    order = sorted(range(len(parts)), key=lambda i: (parts[i] - exact[i], i))
    for i in order[:total_cents - sum(parts)]:
        parts[i] += 1
    return parts
