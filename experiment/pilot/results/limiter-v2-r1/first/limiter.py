"""Sliding-window rate limiter. Standard library only.

Window semantics: at time ``now``, events at or before ``now - window``
are expired, i.e. the window is the half-open interval ``(now - window, now]``.
"""

import math
import threading
from collections import deque


def _require_finite_number(value, name):
    """Raise ValueError unless value is a finite int or float (not bool).

    Ints are always finite, and math.isfinite raises OverflowError on ints
    too large for float conversion, so the finite check applies to floats only.
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number, got {value!r}")
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number, got {value!r}")


class Limiter:
    """Per-key sliding-window rate limiter driven by caller-supplied clocks."""

    def __init__(self, limit, window):
        if isinstance(limit, bool) or not isinstance(limit, int):
            raise ValueError(f"limit must be a positive integer, got {limit!r}")
        if limit <= 0:
            raise ValueError(f"limit must be a positive integer, got {limit!r}")
        _require_finite_number(window, "window")
        if window <= 0:
            raise ValueError(f"window must be a positive finite number, got {window!r}")
        self._limit = limit
        self._window = window
        self._lock = threading.Lock()
        # key -> last timestamp SEEN for that key (accepted or denied).
        # Expiry pruning removes events but never lowers the floor, and
        # invalid calls never move it.
        self._floors = {}
        # key -> deque of accepted timestamps, non-decreasing by the
        # monotonicity rule, so expiry can pop from the front.
        self._events = {}

    def allow(self, key, now):
        """Return True and record an accepted event iff key has fewer than
        ``limit`` accepted events in ``(now - window, now]``."""
        if not isinstance(key, str) or not key:
            raise ValueError(f"key must be a nonempty string, got {key!r}")
        _require_finite_number(now, "now")
        with self._lock:
            floor = self._floors.get(key)
            if floor is not None and now < floor:
                raise ValueError(
                    f"timestamp for key {key!r} decreased: {now!r} < {floor!r}"
                )
            # Valid call (accepted or denied): the floor moves to now.
            self._floors[key] = now
            events = self._events.setdefault(key, deque())
            cutoff = now - self._window
            while events and events[0] <= cutoff:
                events.popleft()
            if len(events) < self._limit:
                events.append(now)
                return True
            return False
