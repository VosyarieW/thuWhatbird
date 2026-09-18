from dataclasses import dataclass, field
from typing import Optional, Any
from datetime import datetime


@dataclass
class ConversationState:
    features: dict = field(default_factory=dict)
    candidates: list = field(default_factory=list)
    turn_count: int = 0
    history: list[dict] = field(default_factory=list)
    phase: str = "COLLECTING"  # COLLECTING | IDENTIFYING | RESULT | END
    asked_features: set = field(default_factory=set)

    def update(self, features: dict):
        for key, value in features.items():
            if value is not None and value != []:
                if key in self.features:
                    if isinstance(self.features[key], list):
                        existing = set(self.features[key])
                        new = set(value) if isinstance(value, list) else {value}
                        self.features[key] = list(existing | new)
                    else:
                        self.features[key] = value
                else:
                    self.features[key] = value

    def missing_features(self) -> list[str]:
        all_dims = ["size", "colors", "behavior", "location", "time", "vocalization", "other_features"]
        return [d for d in all_dims if d not in self.asked_features and not self.features.get(d)]

    def progress(self) -> float:
        if not self.features:
            return 0.0
        filled = len([v for v in self.features.values() if v])
        total = 7
        return min(filled / total, 1.0)

    def mark_asked(self, feature: str):
        self.asked_features.add(feature)

    def add_turn(self, user_input: str, assistant_response: str):
        self.history.append({
            "turn": self.turn_count,
            "user": user_input,
            "assistant": assistant_response,
            "timestamp": datetime.now().isoformat(),
        })
        self.turn_count += 1

    def reset(self):
        self.features = {}
        self.candidates = []
        self.turn_count = 0
        self.history = []
        self.phase = "COLLECTING"
        self.asked_features = set()
