# Weighted bill splitting

`billing` splits an invoice total between payers. Today every payer pays the
same (`split_evenly`). Customers now want to split by weight, for example by
floor area or by nights stayed.

Add `split(total_cents, weights)` to `billing/split.py`:

- `total_cents` is an integer number of cents; credit notes are negative.
  `weights` is a list or tuple with one weight per payer. A weight is a
  non-negative `int`, `float`, `Decimal` or `Fraction`.
- It returns a list of integer cents, one per payer, in the same order.
- The parts add up to `total_cents` exactly, for any total and any weights.
- No payer is ever a whole cent or more away from their exact proportional
  share.
- A payer with weight zero pays nothing.
- With equal weights the result is exactly what `split_evenly` returns today.
  Reports that customers already received must not change.
- The same input always gives the same result.
- Anything else raises `ValueError`: a total that is not an integer, no
  weights, a weight that is negative or not a finite number, weights that are
  all zero.

Also give `shares_report` in `billing/report.py` an optional third argument,
`shares_report(total_cents, names, weights=None)`, that splits by the weights
when they are given and raises `ValueError` when there is not one weight per
name. Without weights its output stays exactly as it is.

Python standard library only. Include tests that demonstrate the behaviour. Run
`python3 -m unittest discover -v`. Do not inspect any held-out evaluator outside
this directory.
