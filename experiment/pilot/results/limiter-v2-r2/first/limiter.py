"""Sliding-window rate limiter.

A ``Limiter`` accepts an event for a key if that key has fewer than
``limit`` accepted events strictly inside the trailing ``window``:
at time ``now``, events at or before ``now - window`` are expired.

Every key carries a lifetime monotonic floor: after any valid call
(accepted or denied) for a key, later calls for that key must pass a
``now`` that is equal or greater, or they raise ``ValueError`` without
changing state. Calls for different keys are fully independent.

``allow`` is thread-safe: validation, floor update, expiry and the
limit decision all happen under one lock, so concurrent calls for the
same key can never oversell the limit.
"""

import math
import threading
from collections import deque
from fractions import Fraction
from numbers import Real


def _validate_real(value, *, positive):
    """Raise ValueError unless ``value`` is a finite Real (never a bool).

    With ``positive=True`` the value must also be strictly greater than
    zero. Type checks happen before any comparison so invalid inputs
    raise ValueError, never TypeError. Ints too large for float (e.g.
    10**400) are finite and valid; converting them would raise
    OverflowError, so they are handled explicitly.
    """
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError(f"expected a real number, got {type(value).__name__!r}")
    if isinstance(value, float):
        finite = math.isfinite(value)
    else:
        try:
            as_float = float(value)
        except OverflowError:
            # An int too large to convert to float is a huge finite value.
            as_float = 1.0
        except (TypeError, ValueError):
            raise ValueError("expected a finite real number") from None
        finite = math.isfinite(as_float)
    if not finite:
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
        self._window_frac = Fraction(window)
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
            record = self._records.get(key)
            if record is None:
                record = _KeyRecord()
                self._records[key] = record
            else:
                # Lifetime floor: every valid call (accepted or denied)
                # has advanced it; a decreasing timestamp is rejected
                # before any state is touched.
                if now < record.floor:
                    raise ValueError(
                        "timestamps for a key must never decrease"
                    )
            record.floor = now
            cutoff = Fraction(now) - self._window_frac
            events = record.events
            while events and not Fraction(events[0]) > cutoff:
                events.popleft()
            if len(events) < self._limit:
                events.append(now)
                return True
            return False
