"""Sliding-window rate limiter.

At most `limit` accepted events per key within any trailing `window` of time.
Standard library only; thread-safe via a single lock guarding all per-key
state.
"""

import math
import numbers
import threading
from collections import deque


def _isfinite(value):
    # Any int is finite; math.isfinite() would raise OverflowError when
    # converting a huge int to float. Other non-float Reals (e.g.
    # Fraction) can hit the same conversion overflow and are finite too;
    # only float inf/nan actually fail isfinite.
    if isinstance(value, int):
        return True
    try:
        return math.isfinite(value)
    except OverflowError:
        return True


class Limiter:
    def __init__(self, limit, window):
        if isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0:
            raise ValueError(
                "limit must be a positive integer, not a bool"
            )
        if (
            isinstance(window, bool)
            or not isinstance(window, numbers.Real)
            or not _isfinite(window)
            or window <= 0
        ):
            raise ValueError(
                "window must be a positive finite number, not a bool"
            )
        self._limit = limit
        self._window = window
        self._events = {}  # key -> deque of accepted timestamps
        self._last = {}  # key -> last valid timestamp seen for that key
        self._lock = threading.Lock()

    def allow(self, key, now):
        if not isinstance(key, str) or not key:
            raise ValueError("key must be a nonempty string")
        if (
            isinstance(now, bool)
            or not isinstance(now, numbers.Real)
            or not _isfinite(now)
        ):
            raise ValueError("now must be a finite number, not a bool")

        with self._lock:
            last = self._last.get(key)
            if last is not None and now < last:
                # Invalid call: state (including the high-water mark) is
                # left untouched.
                raise ValueError(
                    "timestamp must never decrease for a given key"
                )
            history = self._events.get(key)
            if history is None:
                history = self._events[key] = deque()
            # Events at or before now - window are expired.
            cutoff = now - self._window
            while history and history[0] <= cutoff:
                history.popleft()
            # The high-water mark advances on every valid call, allowed or
            # denied.
            self._last[key] = now
            if len(history) < self._limit:
                history.append(now)
                return True
            return False
