from dataclasses import dataclass, field

from .knowledge_base import BirdSpecies, KnowledgeBase


@dataclass
class Candidate:
    species: BirdSpecies
    probability: float
    reasons: list[str] = field(default_factory=list)

    def __lt__(self, other):
        return self.probability > other.probability


WEIGHTS = {
    "colors": 0.30,
    "size": 0.20,
    "behavior": 0.20,
    "location": 0.15,
    "season": 0.15,
}


class Reasoner:
    def __init__(self, kb: KnowledgeBase):
        self.kb = kb

    def calculate_probabilities(self, features: dict) -> list[Candidate]:
        all_species = self.kb.all_species()
        candidates = []

        for species in all_species:
            score, reasons = self._score_species(species, features)
            if score > 0:
                candidates.append(Candidate(
                    species=species,
                    probability=score,
                    reasons=reasons
                ))

        candidates.sort()
        return candidates

    def _score_species(self, species: BirdSpecies, features: dict) -> tuple[float, list[str]]:
        total_score = 0.0
        total_weight = 0.0
        reasons = []
        bird_features = species.features

        if features.get("colors") and bird_features.get("color"):
            user_colors = set(features["colors"])
            bird_colors = set()
            for v in bird_features["color"].values():
                bird_colors.add(v)
                bird_colors.add(v)
            overlap = user_colors & bird_colors
            if overlap:
                s = 0.30 * (len(overlap) / max(len(user_colors), 1))
                total_score += s
                total_weight += 0.30
                reasons.append(f"颜色匹配: {', '.join(overlap)}")

        if features.get("size") and bird_features.get("size"):
            if features["size"] in bird_features["size"]:
                total_score += 0.20
                total_weight += 0.20
                reasons.append(f"体型匹配: {features['size']}")
            elif bird_features["size"]:
                total_weight += 0.20

        if features.get("behavior") and bird_features.get("behavior"):
            user_beh = set(features["behavior"])
            bird_beh = set(bird_features["behavior"])
            if user_beh & bird_beh:
                total_score += 0.20
                total_weight += 0.20
                reasons.append(f"行为匹配: {', '.join(user_beh & bird_beh)}")
            else:
                total_weight += 0.20

        if features.get("location") and bird_features.get("habitat"):
            total_score += 0.15
            total_weight += 0.15
            reasons.append(f"栖息地匹配")

        if features.get("season") and bird_features.get("season"):
            total_score += 0.15
            total_weight += 0.15
            reasons.append(f"季节匹配")

        final_score = total_score / total_weight if total_weight > 0 else 0.0
        return min(final_score, 1.0), reasons

    def rank_candidates(self, features: dict, top_n: int = 5) -> list[Candidate]:
        candidates = self.calculate_probabilities(features)
        return candidates[:top_n]
