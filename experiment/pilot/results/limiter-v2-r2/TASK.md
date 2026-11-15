# Sliding-window rate limiter

Implement `Limiter` in `limiter.py` using Python's standard library only.

`Limiter(limit, window)` accepts a positive integer limit (not a bool) and a
positive finite numeric window (not a bool). Invalid construction raises
`ValueError`. `allow(key, now)` returns `True` and records an accepted event if
that key has fewer than `limit` accepted events in the trailing window. A key
is a nonempty string. `now` is a finite number (not a bool). Invalid calls raise
`ValueError` without changing state. At time `now`, events at or before
`now - window` are expired. Denied requests never add events. Each key has its
own history. For a given key timestamps may be equal but must never decrease;
a decreasing timestamp, including after a denied call, raises `ValueError`
without changing state. Calls for different keys can use unrelated timestamps.

Concurrent calls for the same key must never accept more than the limit within
the window. `allow` must be thread-safe. Do not add dependencies. Include tests
that demonstrate the behavior. Run `python3 -m unittest -v test_public` and any
tests you add. Do not inspect any held-out evaluator outside this directory.
