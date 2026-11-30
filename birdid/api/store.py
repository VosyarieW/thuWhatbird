"""In-memory session store (thread-safe)."""
from __future__ import annotations

import threading
import uuid


class SessionStore:
    def __init__(self):
        self._data: dict[str, dict] = {}
        self._lock = threading.Lock()

    def create(self) -> str:
        sid = uuid.uuid4().hex
        with self._lock:
            self._data[sid] = {
                "observed": {},
                "asked": [],
                "turn": 0,
                "history": [],
                "season": None,
            }
        return sid

    def get(self, sid: str) -> dict | None:
        with self._lock:
            data = self._data.get(sid)
            return dict(data) if data is not None else None

    def set(self, sid: str, state: dict):
        with self._lock:
            self._data[sid] = state

    def exists(self, sid: str) -> bool:
        with self._lock:
            return sid in self._data
