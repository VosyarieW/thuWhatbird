"""Conversation state tracking."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class State:
    observed: dict = field(default_factory=dict)
    asked: set[str] = field(default_factory=set)
    turn: int = 0
    history: list[dict] = field(default_factory=list)
    season: str | None = None

    def update(self, new_features: dict) -> set[str]:
        """Merge new features; returns the set of dimensions actually added."""
        added = set()
        for key, value in new_features.items():
            if value in (None, "", []):
                continue
            if key in self.observed:
                if isinstance(self.observed[key], list) and isinstance(value, list):
                    merged = list(set(self.observed[key]) | set(value))
                    if len(merged) > len(self.observed[key]):
                        self.observed[key] = merged
                        added.add(key)
                else:
                    self.observed[key] = value
                    added.add(key)
            else:
                self.observed[key] = value
                added.add(key)
        return added

    def mark_asked(self, dim: str):
        self.asked.add(dim)

    def record_turn(self, user: str, assistant: str):
        self.history.append({"turn": self.turn, "user": user, "assistant": assistant})
        self.turn += 1

    def set_season(self, season: str | None):
        self.season = season

    def to_dict(self) -> dict:
        return {
            "observed": self.observed,
            "asked": sorted(self.asked),
            "turn": self.turn,
            "history": self.history,
            "season": self.season,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "State":
        state = cls()
        state.observed = data.get("observed", {}) or {}
        state.asked = set(data.get("asked", []) or [])
        state.turn = int(data.get("turn", 0) or 0)
        state.history = data.get("history", []) or []
        state.season = data.get("season")
        return state
