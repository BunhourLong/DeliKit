def format_cents(cents):
    """Format integer cents as a decimal amount: -1234 -> '-12.34'."""
    sign = "-" if cents < 0 else ""
    units, rest = divmod(abs(cents), 100)
    return "%s%d.%02d" % (sign, units, rest)
