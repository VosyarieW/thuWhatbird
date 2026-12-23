"""Conversation state tracking."""
from __future__ import annotations

import re
from datetime import datetime, timezone, timedelta
from dataclasses import dataclass, field


def season_for_month(month):
    return "冬春夏秋"[month % 12 // 3]


def current_season():
    return season_for_month(datetime.now(timezone(timedelta(hours=8))).month)


def observation_date(text):
    matches = re.findall(r"(?<!\d)(0?[1-9]|1[0-2])月|([春夏秋冬])(?:季|天|末|初|$)", text.strip())
    if matches:
        month, season = matches[-1]
        return (season, None) if season else (season_for_month(int(month)), int(month))
    return None, None


def explicit_season(text):
    return observation_date(text)[0]


@dataclass
class State:
    observed: dict = field(default_factory=dict)
    asked: set[str] = field(default_factory=set)
    turn: int = 0
    history: list[dict] = field(default_factory=list)
    season: str | None = field(default_factory=current_season)
    context_start: int = 0
    skips: int = 0
    pending_part: str = ""
    month: int | None = None
    shown: list[str] = field(default_factory=list)
    preference: dict[str, float] = field(default_factory=dict)
    places: list[str] = field(default_factory=list)

    def update(self, new_features: dict) -> set[str]:
        """Merge new features; returns the set of dimensions actually added."""
        added = set()
        for key, value in new_features.items():
            if value in (None, "", []):
                continue
            if key == "part_colors":
                self.observed.setdefault(key, {}).update(value)
                added.add(key)
            elif key in self.observed:
                if isinstance(self.observed[key], list) and isinstance(value, list):
                    merged = list(dict.fromkeys(self.observed[key] + value))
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
            "context_start": self.context_start,
            "pending_part": self.pending_part,
            "month": self.month,
            "shown": self.shown,
            "preference": self.preference,
            "places": self.places,
            "skips": self.skips,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "State":
        state = cls()
        state.observed = data.get("observed", {}) or {}
        state.asked = set(data.get("asked", []) or [])
        state.turn = int(data.get("turn", 0) or 0)
        state.history = data.get("history", []) or []
        state.season = data.get("season", state.season)
        state.context_start = data.get("context_start", 0)
        state.skips = int(data.get("skips", 0))
        state.pending_part = data.get("pending_part", "")
        state.month = data.get("month")
        state.shown = data.get("shown", [])
        state.preference = data.get("preference", {})
        state.places = data.get("places", [])
        return state
