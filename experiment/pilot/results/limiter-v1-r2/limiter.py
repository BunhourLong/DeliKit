"""Sliding-window rate limiter (standard library only)."""

import math
import threading
from collections import deque
from fractions import Fraction


def _finite_number(value):
    """Return True if value is an int or float (not bool) and finite."""
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return True  # ints are always finite
    if isinstance(value, float):
        return math.isfinite(value)
    return False


class Limiter:
    """Thread-safe sliding-window rate limiter keyed by arbitrary strings.

    An event recorded at time t is in-window at time `now` iff t > now - window.
    Numeric arguments are accepted as int or float (bool is rejected even
    though it subclasses int); ints are always finite, floats must be finite.
    """

    def __init__(self, limit, window):
        if isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0:
            raise ValueError("limit must be a positive integer")
        if not _finite_number(window) or window <= 0:
            raise ValueError("window must be a positive finite number")
        self._limit = limit
        self._window = window
        self._lock = threading.Lock()
        self._events = {}  # key -> deque of accepted timestamps
        self._last = {}  # key -> last timestamp seen (accepted or denied)

    def allow(self, key, now):
        """Maybe record an event for `key` at time `now`.

        Returns True and records the event if the key has fewer than `limit`
        accepted events in the trailing window; otherwise returns False.
        Raises ValueError on invalid arguments or a decreasing timestamp,
        without changing state.
        """
        if not isinstance(key, str) or not key:
            raise ValueError("key must be a nonempty string")
        if not _finite_number(now):
            raise ValueError("now must be a finite number")

        with self._lock:
            last = self._last.get(key)
            if last is not None and now < last:
                raise ValueError(
                    "timestamp must never decrease for a given key")

            # Cutoff must be total before any state mutation: int/int
            # arithmetic and int/float comparison are exact in Python; only
            # converting a huge int to float overflows. Fall back to exact
            # Fraction arithmetic on OverflowError rather than +/-inf, which
            # would wrongly purge an event recorded at the huge timestamp.
            try:
                cutoff = now - self._window
            except OverflowError:
                cutoff = Fraction(now) - Fraction(self._window)

            self._last[key] = now

            events = self._events.get(key)
            if events is None:
                events = deque()
                self._events[key] = events

            while events and events[0] <= cutoff:
                events.popleft()

            if len(events) >= self._limit:
                return False

            events.append(now)
            return True
