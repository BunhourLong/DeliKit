# Duration strings

Implement `parse_duration(text)` and `format_duration(ms)` in `duration.py`
using Python's standard library only.

## parse_duration(text) -> int

Returns the duration as a whole number of milliseconds.

- `text` must be a `str`; anything else raises `TypeError`.
- Leading and trailing ASCII spaces (`" "`) are ignored. No other whitespace is
  allowed anywhere.
- After trimming, the text is one or more components with nothing between them.
  A component is a number immediately followed by a unit.
- Units, largest first: `d` (24 h), `h` (60 m), `m` (60 s), `s` (1000 ms), `ms`.
  Units are lowercase only.
- Components appear in strictly descending unit order, so each unit appears at
  most once: `1h30m` is valid; `30m1h` and `1m1m` are not. Units may be skipped.
- A number is one or more ASCII digits `0`-`9`. Leading zeros are allowed. There
  is no sign, exponent, separator or any other digit character.
- Only the last component may have a fraction: a `.` followed by one or more
  ASCII digits (`1.5h`, `0.25s`). `.5s` and `1.s` are invalid.
- A component may exceed the next larger unit (`90m`, `36h`). There is no upper
  limit on size, and the result is exact for input of any length.
- The total must be a whole number of milliseconds: `0.001s` is 1; `0.0005s`
  and `0.5ms` are invalid.
- Text that does not follow these rules raises `ValueError`.

## format_duration(ms) -> str

- `ms` must be an `int` that is not a `bool`; anything else raises `TypeError`.
  A negative value raises `ValueError`.
- Returns the canonical form: every unit from `d` down to `ms` whose count is
  not zero, largest first, without fractions, each count below the size of the
  next larger unit except days (`90000` gives `1m30s`). Zero gives `0s`.
- `parse_duration(format_duration(n)) == n` for every valid `n`.

Include tests that demonstrate the behaviour. Run
`python3 -m unittest -v test_public` and any tests you add. Do not inspect files
outside this directory.
