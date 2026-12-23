"""Deterministic Bayesian scoring and probability normalization.

All probability computation lives here as pure functions (no I/O, no LLM), so
results are reproducible and unit-testable.
"""
from __future__ import annotations

import math

from . import ontology, fieldmarks
from .species import Species

# Likelihood floors so a single mismatch never wipes a candidate out (a user
# may misremember, or our DB may be incomplete).
MISS_FLOOR = 0.15
SIZE_MISMATCH = 0.2
UNKNOWN_FEATURE = 0.5


def _season_factor(species: Species, season: str | None) -> float:
    if season is None:
        return 1.0
    res = species.residency
    if res == "留鸟" or not res:
        if species.observed_seasons:
            return 1.0 if season in species.observed_seasons else 0.6
        return 1.0
    if res == "夏候鸟":
        return 1.0 if season in ("春", "夏") else 0.35
    if res == "冬候鸟":
        return 1.0 if season in ("秋", "冬") else 0.35
    if res == "过境鸟":
        return 1.0 if season in ("春", "秋") else 0.35
    if res == "迷鸟":
        return 0.3
    return 1.0


def log_prior(species: Species, season: str | None, strength=1.0) -> float:
    weight = ontology.COMMONNESS_WEIGHT.get(species.commonness, 0.3)
    return strength * math.log(max(weight, 1e-3)) + math.log(_season_factor(species, season))


def _jaccard(species_vals: list[str], user_vals: list[str]) -> float:
    s, u = set(species_vals), set(user_vals)
    inter = len(s & u)
    union = len(s | u)
    return inter / union if union else 0.0


def _color_likelihood(species_colors: list[str], user_colors: list[str]) -> float:
    if not user_colors:
        return 1.0
    if not species_colors:
        return UNKNOWN_FEATURE
    return max(_jaccard(species_colors, user_colors), MISS_FLOOR)


def _set_likelihood(species_vals: list[str], user_vals: list[str]) -> float:
    # Coverage: does the species do/have what the user observed? Extra items in
    # the DB are expected (a bird can be 树栖+地栖+飞行...) and are not penalized.
    if not user_vals:
        return 1.0
    if not species_vals:
        return UNKNOWN_FEATURE
    overlap = len(set(species_vals) & set(user_vals))
    return max(overlap / len(user_vals), MISS_FLOOR)


def _size_likelihood(species_size: str, user_size: str) -> float:
    if not user_size:
        return 1.0
    if not species_size:
        return UNKNOWN_FEATURE
    if user_size == "偏小":
        # A vague comparison is weaker than an explicit size reference.
        return 1.0 if species_size in ("微型", "小型") else 0.65
    return 1.0 if species_size == user_size else SIZE_MISMATCH


def _part_color_likelihood(species_pc: dict, user_pc: dict) -> float:
    if not user_pc:
        return 1.0
    if not species_pc:
        return UNKNOWN_FEATURE
    scores = []
    for part, color in user_pc.items():
        color = str(color)
        if part in species_pc:
            db = species_pc[part]
            # "红棕" and "棕红" carry the same two colors. A single shared
            # color is weaker evidence than a full match.
            if color in db or set(color) == set(db):
                scores.append(1.0)
            elif db in color:
                scores.append(0.6)
            else:
                scores.append(0.25)
        else:
            scores.append(0.5)
    return sum(scores) / len(scores)


def _char_jaccard(a: str, b: str) -> float:
    sa, sb = set(a), set(b)
    inter = len(sa & sb)
    if inter == 0:
        return 0.0
    return inter / max(len(sa), len(sb))


def _bigrams(s: str) -> set:
    return {s[i : i + 2] for i in range(len(s) - 1)}


# Minimal synonym normalization so short phrases with common variants still
# match (the LLM reranker is the primary semantic signal; this is the offline
# fallback).
_MARK_SYNONYMS = [
    ("羽冠", "冠"), ("冠羽", "冠"), ("头顶冠", "冠"),
    ("尾长", "长尾"), ("长尾", "长尾"),
    ("腿长", "长腿"), ("长腿", "长腿"),
    ("颈长", "长颈"), ("长颈", "长颈"),
]


def _expand_mark(m: str) -> list[str]:
    variants = [m]
    for a, b in _MARK_SYNONYMS:
        if a in m and b not in m:
            variants.append(m.replace(a, b))
    return variants


def _mark_similarity(a: str, b: str) -> float:
    if a in b or b in a:
        return 1.0
    cj = _char_jaccard(a, b)
    ba, bb = _bigrams(a), _bigrams(b)
    bj = len(ba & bb) / max(len(ba), len(bb)) if ba and bb else 0.0
    return max(cj, bj)


def _marks_likelihood(species_marks: list[str], user_marks: list[str]) -> float:
    if not user_marks:
        return 1.0
    if not species_marks:
        return UNKNOWN_FEATURE
    best = 0.0
    for um in user_marks:
        best_u = 0.0
        for uvar in _expand_mark(um):
            for sm in species_marks:
                best_u = max(best_u, _mark_similarity(uvar, sm))
        best += best_u
    return max(best / len(user_marks), MISS_FLOOR)


def log_likelihood(species: Species, observed: dict) -> float:
    f = species.features
    l = 0.0
    if observed.get("colors"):
        # A correctly described bill or leg need not be a main plumage color.
        accents = {c for part, color in observed.get("part_colors", {}).items()
                   if part in ("beak", "leg", "eye") for c in color
                   if c in f.part_colors.get(part, "") and c not in f.colors}
        plumage = [c for c in observed["colors"] if c not in accents]
        l += math.log(_color_likelihood(f.colors, plumage))
    if observed.get("part_colors"):
        l += math.log(_part_color_likelihood(f.part_colors, observed["part_colors"]))
    if observed.get("marks"):
        l += math.log(_marks_likelihood(f.marks, observed["marks"]))
    if observed.get("size"):
        l += math.log(_size_likelihood(f.size, observed["size"]))
    if observed.get("behavior"):
        l += math.log(_set_likelihood(f.behavior, observed["behavior"]))
    if observed.get("habitat"):
        # Flying is compatible with almost every site. Keep a more specific location.
        sites = [h for h in observed["habitat"] if h != "空中"]
        l += math.log(_set_likelihood(f.habitat, sites or observed["habitat"]))
    if observed.get("time"):
        # time-of-day is weakly discriminative; ignore in scoring for now
        pass
    return l


def _softmax(logits: list[float], temperature: float) -> list[float]:
    if not logits:
        return []
    x = [v / temperature for v in logits]
    m = max(x)
    exps = [math.exp(v - m) for v in x]
    total = sum(exps)
    return [e / total for e in exps]


def posterior(
    species_list: list[Species],
    observed: dict,
    season: str | None = None,
    temperature: float = 1.0,
    log_adjustments: dict[str, float] | None = None,
) -> list[tuple[Species, float]]:
    """Return [(species, probability)] sorted by probability, summing to 1."""
    if not species_list:
        return []
    # Strong localized evidence can outweigh encounter frequency, never the season.
    strength = 0.45 if observed.get("cues") else 1.0
    logits = [
        log_prior(s, season, strength) + log_likelihood(s, observed)
        + fieldmarks.score(s, observed) + (log_adjustments or {}).get(s.id, 0.0)
        for s in species_list
    ]
    probs = _softmax(logits, temperature)
    ranked = sorted(zip(species_list, probs), key=lambda x: x[1], reverse=True)
    return ranked


def entropy(probs: list[float]) -> float:
    return -sum(p * math.log(p) for p in probs if p > 0)
