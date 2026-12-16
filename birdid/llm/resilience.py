"""One circuit per model stage. No lock is held during inference."""
import logging
from threading import Lock
from time import monotonic

logger = logging.getLogger(__name__)


class BudgetExceeded(Exception):
    """The local service has exhausted its model-call allowance."""


class Circuit:
    def __init__(self, stage, threshold=3, cooldown=60, clock=monotonic):
        self.stage = stage
        self.threshold, self.cooldown, self.clock = threshold, cooldown, clock
        self._lock = Lock()
        self._failures = 0
        self._until = None
        self._probing = False
        self._generation = 0
        self.fallbacks = 0

    def call(self, operation, fallback):
        start = self.clock()
        with self._lock:
            generation = self._generation
            blocked = self._until is not None and (self._probing or start < self._until)
            if self._until is not None and not blocked:
                self._probing = True
        if blocked:
            cause = "circuit_open"
        else:
            try:
                result = operation()
            except Exception as error:
                # Avoid logging SDK exception strings, which can include user data.
                cause = type(error).__name__
                with self._lock:
                    if generation == self._generation:
                        self._probing = False
                        if not isinstance(error, BudgetExceeded):
                            self._failures += 1
                            if self._failures >= self.threshold:
                                self._until = self.clock() + self.cooldown
                                self._generation += 1
            else:
                with self._lock:
                    if generation == self._generation:
                        self._failures = 0
                        self._probing = False
                        self._until = None
                return result
        with self._lock:
            self.fallbacks += 1
        logger.warning("llm_fallback stage=%s cause=%s elapsed_ms=%.1f",
                       self.stage, cause, (self.clock() - start) * 1000)
        return fallback()
