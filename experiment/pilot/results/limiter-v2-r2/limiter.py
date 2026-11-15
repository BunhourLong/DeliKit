"""Sliding-window rate limiter.

A ``Limiter`` accepts an event for a key if that key has fewer than
``limit`` accepted events strictly inside the trailing ``window``:
at time ``now``, events at or before ``now - window`` are expired.

Every key carries a lifetime monotonic floor: after any valid call
(accepted or denied) for a key, later calls for that key must pass a
``now`` that is equal or greater, or they raise ``ValueError`` without
changing state. Calls for different keys are fully independent.

``allow`` is thread-safe: key and ``now`` validation run before the
lock; under one lock, the monotonic-floor check, the cutoff
computation, expiry and the limit decision are performed together, so
concurrent calls for the same key can never oversell the limit. A
rejected call raises ``ValueError`` before any state is created or
changed.
"""

import math
import threading
from collections import deque
from fractions import Fraction
from numbers import Rational


def _as_fraction(value):
    """Convert a validated Rational or float to a Fraction.

    Well-behaved inputs never fail, but a pathological ``numbers.Rational``
    subclass could raise from ``Fraction``; converting is kept behind a
    guard so invalid input can only ever produce ValueError, never
    TypeError.
    """
    try:
        return Fraction(value)
    except (TypeError, ValueError, OverflowError):
        raise ValueError("expected a finite real number") from None


def _validate_real(value, *, positive):
    """Raise ValueError unless ``value`` is a finite number (never a bool).

    The accepted numeric scope is ``numbers.Rational`` instances (ints of
    any size and Fractions, always finite) or ``float`` instances (which
    must be finite: NaN and the infinities are rejected). Any other
    ``numbers.Real`` (e.g. a custom Real that is neither Rational nor
    float), Decimal, complex, str and None are rejected with ValueError,
    never TypeError. Type checks happen before any comparison, so an
    invalid input can never raise from ``Fraction()`` or comparison
    arithmetic.
    """
    if isinstance(value, bool) or not isinstance(value, (Rational, float)):
        raise ValueError(f"expected a real number, got {type(value).__name__!r}")
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError("value must be finite")
    if positive and value <= 0:
        raise ValueError("value must be positive")


class _KeyRecord:
    """Per-key state: monotonic floor plus accepted event timestamps."""

    __slots__ = ("floor", "events")

    def __init__(self):
        self.floor = None
        self.events = deque()


class Limiter:
    """Sliding-window rate limiter keyed by nonempty strings."""

    def __init__(self, limit, window):
        if isinstance(limit, bool) or not isinstance(limit, int):
            raise ValueError("limit must be an integer, not a bool")
        if limit <= 0:
            raise ValueError("limit must be positive")
        _validate_real(window, positive=True)
        self._limit = limit
        self._window = window
        self._window_frac = _as_fraction(window)
        self._lock = threading.Lock()
        self._records = {}

    def allow(self, key, now):
        """Maybe accept an event for ``key`` at time ``now``.

        Returns True and records the event if the key has fewer than
        ``limit`` accepted events inside the trailing window; returns
        False otherwise. Denied calls never add events. Invalid input
        raises ValueError without changing any state.
        """
        if not isinstance(key, str) or not key:
            raise ValueError("key must be a nonempty string")
        _validate_real(now, positive=False)
        with self._lock:
            # Pure reads first: the monotonicity comparison must happen
            # before any state is created or advanced, so a rejected
            # call cannot mutate anything.
            record = self._records.get(key)
            if record is not None and now < record.floor:
                # Lifetime floor: every valid call (accepted or denied)
                # has advanced it.
                raise ValueError(
                    "timestamps for a key must never decrease"
                )
            # Fallible step: compute the cutoff before creating a record
            # or advancing any floor, so failure here leaves no trace.
            cutoff = _as_fraction(now) - self._window_frac
            if record is None:
                record = _KeyRecord()
                self._records[key] = record
            record.floor = now
            events = record.events
            while events and not _as_fraction(events[0]) > cutoff:
                events.popleft()
            if len(events) < self._limit:
                events.append(now)
                return True
            return False
