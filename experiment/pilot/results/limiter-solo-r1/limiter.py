"""Sliding-window rate limiter (standard library only)."""

import math
import threading
from collections import deque


def _is_finite(value):
    # math.isfinite rejects ints too large for float with OverflowError;
    # such an int is still a finite number.
    try:
        return math.isfinite(value)
    except OverflowError:
        return True


class Limiter:
    """Sliding-window rate limiter keyed by arbitrary string keys.

    Each key keeps its own history of accepted events. At time ``now``,
    events at or before ``now - window`` are expired. ``allow`` returns
    True and records an event when the key has fewer than ``limit``
    accepted events left in the trailing window; denied calls record
    nothing. Calls for a key must use timestamps that never decrease
    (equal is fine), counting denied calls too.
    """

    def __init__(self, limit, window):
        if isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0:
            raise ValueError("limit must be a positive integer (not a bool)")
        if (isinstance(window, bool) or not isinstance(window, (int, float))
                or not _is_finite(window) or window <= 0):
            raise ValueError("window must be a positive finite number (not a bool)")
        self._limit = limit
        self._window = window
        self._events = {}  # key -> deque of accepted timestamps (oldest first)
        self._last = {}    # key -> most recent valid timestamp seen
        self._lock = threading.Lock()

    def allow(self, key, now):
        if not isinstance(key, str) or not key:
            raise ValueError("key must be a nonempty string")
        if (isinstance(now, bool) or not isinstance(now, (int, float))
                or not _is_finite(now)):
            raise ValueError("now must be a finite number (not a bool)")

        with self._lock:
            last = self._last.get(key)
            if last is not None and now < last:
                # Raise before touching any state so the failed call
                # leaves the limiter exactly as it was.
                raise ValueError("timestamp decreased for key %r" % key)
            self._last[key] = now

            events = self._events.get(key)
            if events is None:
                events = self._events[key] = deque()
            cutoff = now - self._window
            while events and events[0] <= cutoff:
                events.popleft()
            if len(events) >= self._limit:
                return False
            events.append(now)
            return True
