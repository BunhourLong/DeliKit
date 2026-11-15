"""Sliding-window rate limiter (Python standard library only)."""

import math
import threading
from collections import deque
from fractions import Fraction


def _is_finite_number(value):
    """True for a finite int or float, False otherwise (bools excluded).

    Python integers are always finite, so they must never be converted to
    float here: ``math.isfinite(10**400)`` raises OverflowError even though
    such an integer is a perfectly valid finite number.
    """
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return True
    return isinstance(value, float) and math.isfinite(value)


class Limiter:
    """Per-key sliding-window rate limiter.

    At time ``now`` for a given key, accepted events at or before
    ``now - window`` are expired. Denied requests never add events.
    Timestamps for a key may be equal but must never decrease; a decreasing
    timestamp raises ``ValueError`` without changing state, including after
    a denied call. All validation failures raise ``ValueError`` without
    changing state.
    """

    def __init__(self, limit, window):
        if isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0:
            raise ValueError("limit must be a positive integer, not a bool")
        if (
            not _is_finite_number(window)
            or window <= 0
        ):
            raise ValueError("window must be a positive finite number, not a bool")
        self._limit = limit
        self._window = window
        self._lock = threading.Lock()
        self._events = {}  # key -> deque of accepted timestamps (non-decreasing)
        self._last_now = {}  # key -> latest valid timestamp seen, even if denied

    def allow(self, key, now):
        """Return True and record an event if ``key`` is under ``limit`` in the
        trailing window; return False otherwise. Raises ``ValueError`` on
        invalid arguments without changing state."""
        if not isinstance(key, str) or not key:
            raise ValueError("key must be a nonempty string")
        if not _is_finite_number(now):
            raise ValueError("now must be a finite number, not a bool")

        with self._lock:
            last = self._last_now.get(key)
            if last is not None and now < last:
                raise ValueError(
                    "timestamp must never decrease for a given key"
                )
            # The floor advances on every valid call, accepted or denied:
            # a later decreasing timestamp must raise even after a denial.
            self._last_now[key] = now

            events = self._events.setdefault(key, deque())
            # Preserve ordinary float subtraction; use exact arithmetic for
            # mixed ints and floats so large ints are never rounded or overflow.
            if isinstance(now, type(self._window)):
                cutoff = now - self._window
            else:
                cutoff = Fraction(now) - Fraction(self._window)
            # Timestamps are non-decreasing, so the deque is sorted and
            # expiry only ever pops from the left.
            while events and events[0] <= cutoff:
                events.popleft()

            if len(events) < self._limit:
                events.append(now)
                return True
            return False
