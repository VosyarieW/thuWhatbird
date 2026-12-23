"""Follow-up question selection via expected information gain."""
from __future__ import annotations

from collections import defaultdict

from . import bayes, ontology
from .species import Species

_SIZE_OPTIONS = "、".join(f"{name}（{length}）" for name, length in ontology.SIZE_REFERENCES)

# Dimension -> friendly question template (with options).
QUESTION_TEMPLATES = {
    "size": f"它大概有多大？像{_SIZE_OPTIONS}那么大？",
    "colors": "它的主要颜色是什么？",
    "behavior": "它主要在做什么？（树上 / 地上 / 水里 / 飞）",
    "habitat": "它出现在哪里？（树上 / 地上 / 水面 / 建筑）",
    "time": "你是什么时候看到的？（早晨 / 中午 / 傍晚 / 夜间）",
    "vocalization": "它叫了吗？是什么声音？",
}


def known_position(observed):
    return set(observed.get("behavior", ())) & {"地栖", "树栖", "水栖"}


def distinguishes(dim, ranked):
    """Only ask about differences supported by at least two leading profiles."""
    profiles = set()
    for bird, _ in ranked[:5]:
        value = getattr(bird.features, dim)
        if value:
            profiles.add(value if dim == "size" else frozenset(value))
    return len(profiles) > 1


def choose_dimension(
    species_list: list[Species],
    observed: dict,
    asked: set[str],
    season: str | None = None,
    ranked=None,
) -> str | None:
    """Mutual information under a uniform choice among each bird's known labels."""
    if ranked is None:
        ranked = bayes.posterior(species_list, observed, season=season)
    best_dim, best_gain = None, 1e-9
    for dim in ("size", "colors", "behavior", "habitat"):
        if dim in observed or dim in asked or not distinguishes(dim, ranked):
            continue
        answers = defaultdict(float)
        conditional = coverage = 0.0
        for species, prob in ranked:
            values = getattr(species.features, dim)
            if not values:
                continue
            labels = [values] if dim == "size" else values
            coverage += prob
            weights = [1 / len(labels)] * len(labels)
            conditional += prob * bayes.entropy(weights)
            for label in labels:
                answers[label] += prob / len(labels)
        if coverage:
            gain = coverage * bayes.entropy([p / coverage for p in answers.values()]) - conditional
            if gain > best_gain:
                best_gain, best_dim = gain, dim
    return best_dim


def build_question(dim: str | None, ranked=None, observed=None) -> str | None:
    if not ranked or dim in (None, "size"):
        return QUESTION_TEMPLATES.get(dim)
    options = []
    for species, _ in ranked[:5]:
        for label in getattr(species.features, dim):
            if label not in options:
                options.append(label)
    prompt = QUESTION_TEMPLATES[dim].split("（")[0]
    positions = known_position(observed or {})
    if dim == "habitat" and positions:
        location = {"地栖": "地面", "树栖": "树上", "水栖": "水边"}
        where = location[next(iter(positions))] if len(positions) == 1 else "附近"
        prompt = f"你看到它在{where}活动时，周围是什么环境？"
        if "地栖" in positions:
            options = [x for x in options if x != "空中"]
            options = list(dict.fromkeys(options[:4] + ["其他地方"]))
    return prompt + "（" + " / ".join(options[:5] + ["没看清"]) + "）"


def all_asked(observed: dict, asked: set[str]) -> bool:
    return all(d in observed or d in asked for d in ("size", "colors", "behavior", "habitat"))
