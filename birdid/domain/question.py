"""Follow-up question selection via expected information gain."""
from __future__ import annotations

import math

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


def choose_dimension(
    species_list: list[Species],
    observed: dict,
    asked: set[str],
    season: str | None = None,
) -> str | None:
    """Pick the unasked dimension with the highest expected information gain."""
    candidates = [d for d in ontology.DIMENSIONS if d not in observed and d not in asked]
    if not candidates:
        return None

    ranked = bayes.posterior(species_list, observed, season=season)
    probs = [p for _, p in ranked]
    current_h = bayes.entropy(probs)

    best_dim, best_gain = None, -1.0
    for dim in candidates:
        answers = ontology.DIMENSIONS[dim]
        expected_h = 0.0
        for answer in answers:
            obs2 = {**observed, dim: [answer]}
            p2 = [p for _, p in bayes.posterior(species_list, obs2, season=season)]
            expected_h += bayes.entropy(p2)
        expected_h /= len(answers)
        gain = current_h - expected_h
        if gain > best_gain:
            best_gain, best_dim = gain, dim

    return best_dim


def build_question(dim: str | None) -> str | None:
    if dim is None:
        return None
    return QUESTION_TEMPLATES.get(dim)


def all_asked(observed: dict, asked: set[str]) -> bool:
    return all(d in observed or d in asked for d in ontology.DIMENSIONS)
