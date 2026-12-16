"""Process-local sliding windows. Keys are bounded and expire after inactivity."""
from collections import OrderedDict, deque
import math
from threading import Lock
from time import monotonic


class WindowLimit:
    def __init__(self, limit, seconds=60, *, clock=monotonic, max_keys=10000):
        if limit < 0 or seconds <= 0 or max_keys < 1:
            raise ValueError("Invalid window limit")
        self.limit, self.seconds = limit, seconds
        self.clock, self.max_keys = clock, max_keys
        self._lock = Lock()
        self._events = OrderedDict()

    def retry_after(self, key):
        """Consume one attempt, or return the seconds until another is allowed."""
        with self._lock:
            now = self.clock()
            cutoff = now - self.seconds
            while self._events and next(iter(self._events.values()))[-1] <= cutoff:
                self._events.popitem(last=False)
            if not self.limit or (key not in self._events and len(self._events) >= self.max_keys):
                return self.seconds
            events = self._events.setdefault(key, deque())
            while events and events[0] <= cutoff:
                events.popleft()
            if len(events) >= self.limit:
                return max(1, math.ceil(events[0] - cutoff))
            events.append(now)
            self._events.move_to_end(key)
            return 0
