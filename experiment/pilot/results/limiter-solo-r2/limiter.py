"""Sliding-window rate limiter (standard library only)."""

import math
import threading
from collections import deque


class Limiter:
    """Per-key sliding-window rate limiter.

    `allow(key, now)` accepts an event for `key` at time `now` if the key has
    fewer than `limit` accepted events in the trailing `window`. Denied calls
    never add events. Valid calls for a key must use timestamps that never
    decrease (equal is allowed); a decreasing timestamp raises ValueError.
    """

    def __init__(self, limit, window):
        if isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0:
            raise ValueError("limit must be a positive integer")
        if (
            isinstance(window, bool)
            or not isinstance(window, (int, float))
            or not math.isfinite(window)
            or window <= 0
        ):
            raise ValueError("window must be a positive finite number")
        self._limit = limit
        self._window = window
        # key -> [deque of accepted timestamps, highest timestamp seen]
        self._keys = {}
        self._lock = threading.Lock()

    def allow(self, key, now):
        if not isinstance(key, str) or key == "":
            raise ValueError("key must be a nonempty string")
        if (
            isinstance(now, bool)
            or not isinstance(now, (int, float))
            or not math.isfinite(now)
        ):
            raise ValueError("now must be a finite number")

        with self._lock:
            record = self._keys.get(key)
            if record is not None and now < record[1]:
                raise ValueError(
                    "timestamp must never decrease for a given key"
                )

            events, _ = record or (deque(), None)
            # Expire events at or before now - window.
            cutoff = now - self._window
            while events and events[0] <= cutoff:
                events.popleft()

            if len(events) < self._limit:
                events.append(now)
                self._keys[key] = [events, now]
                return True

            # Denied: no event added, but the seen timestamp still counts
            # as the high-water mark for monotonicity.
            self._keys[key] = [events, now]
            return False
