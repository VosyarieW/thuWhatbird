import json
import os
from typing import Optional
from dataclasses import dataclass, field


@dataclass
class BirdSpecies:
    species_id: str
    name_cn: str
    name_en: str
    category: str
    common_on_campus: bool
    features: dict
    campus_hotspots: list
    similar_species: list

    @classmethod
    def from_dict(cls, d: dict) -> "BirdSpecies":
        return cls(
            species_id=d["species_id"],
            name_cn=d["name_cn"],
            name_en=d.get("name_en", ""),
            category=d.get("category", ""),
            common_on_campus=d.get("common_on_campus", True),
            features=d["features"],
            campus_hotspots=d.get("campus_hotspots", []),
            similar_species=d.get("similar_species", []),
        )

    def match_score(self, features: dict) -> float:
        score = 0.0
        weight = 0.0

        if features.get("size") and self.features.get("size"):
            if features["size"] in self.features["size"]:
                score += 0.20
            weight += 0.20

        if features.get("colors"):
            user_colors = set(features["colors"])
            bird_colors = set()
            color_detail = self.features.get("color", {})
            for v in color_detail.values():
                bird_colors.add(v)
            overlap = user_colors & bird_colors
            if overlap:
                score += 0.30 * (len(overlap) / max(len(user_colors), 1))
            weight += 0.30

        if features.get("behavior") and self.features.get("behavior"):
            user_beh = set(features["behavior"])
            bird_beh = set(self.features["behavior"])
            if user_beh & bird_beh:
                score += 0.20
            weight += 0.20

        if features.get("location") and self.features.get("habitat"):
            score += 0.15
            weight += 0.15

        if features.get("season") and self.features.get("season"):
            score += 0.15
            weight += 0.15

        return score / weight if weight > 0 else 0.0


class KnowledgeBase:
    def __init__(self, birds_file: str):
        self.birds_file = birds_file
        self.species: list[BirdSpecies] = []
        self._load()

    def _load(self):
        path = os.path.join(os.path.dirname(__file__), "..", self.birds_file)
        path = os.path.normpath(path)
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        self.species = [BirdSpecies.from_dict(b) for b in data]

    def filter(self, features: dict) -> list[BirdSpecies]:
        return [b for b in self.species if b.match_score(features) > 0]

    def get_by_id(self, species_id: str) -> Optional[BirdSpecies]:
        for b in self.species:
            if b.species_id == species_id:
                return b
        return None

    def all_species(self) -> list[BirdSpecies]:
        return self.species
