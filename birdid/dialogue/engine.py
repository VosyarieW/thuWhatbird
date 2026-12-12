"""Dialogue orchestration: extract -> score -> decide (answer vs follow-up)."""
from __future__ import annotations

from dataclasses import dataclass, field

from ..domain import bayes, question
from ..domain.species import Species
from .reranker import Reranker, format_observed, fuse
from .state import State, explicit_season
from ..extraction import rules


@dataclass
class Candidate:
    species: Species
    probability: float
    reasons: list[str] = field(default_factory=list)


@dataclass
class Response:
    phase: str  # "result" | "followup" | "unknown"
    candidates: list[Candidate] = field(default_factory=list)
    question: str | None = None
    question_dim: str | None = None
    confidence: float = 0.0


def _reasons(species: Species, observed: dict) -> list[str]:
    reasons = []
    f = species.features
    if observed.get("colors") and f.colors:
        overlap = set(f.colors) & set(observed["colors"])
        if overlap:
            reasons.append(f"颜色匹配 {''.join(sorted(overlap))}")
    if observed.get("part_colors") and f.part_colors:
        matched = [
            p for p, c in observed["part_colors"].items()
            if p in f.part_colors and (c in f.part_colors[p] or f.part_colors[p] in c)
        ]
        if matched:
            reasons.append(f"部位颜色匹配 {','.join(matched)}")
    if observed.get("marks") and f.marks:
        if any(
            um in sm or sm in um or len(set(um) & set(sm)) > 0
            for um in observed["marks"] for sm in f.marks
        ):
            reasons.append("特征描述匹配")
    if observed.get("size") and f.size:
        if f.size == observed["size"]:
            reasons.append(f"体型 {f.size}")
    if observed.get("behavior") and f.behavior:
        overlap = set(f.behavior) & set(observed["behavior"])
        if overlap:
            reasons.append("行为一致")
    if species.residency:
        reasons.append(species.residency)
    return reasons


class Engine:
    def __init__(
        self,
        species_list: list[Species],
        extractor,
        confidence_threshold: float = 0.70,
        max_turns: int = 10,
        temperature: float = 0.6,
        rerank: bool = True,
        rerank_lam: float = 0.5,
        rerank_top_k: int = 15,
        reranker: Reranker | None = None,
        state: State | None = None,
    ):
        self.species_list = species_list
        self.extractor = extractor
        self.confidence_threshold = confidence_threshold
        self.max_turns = max_turns
        self.temperature = temperature
        self.rerank = rerank
        self.reranker = reranker or Reranker(lam=rerank_lam, top_k=rerank_top_k)
        self.state = state if state is not None else State()

    def reset(self):
        self.state = State()

    def load_state(self, state: State):
        self.state = state

    def _rank(self) -> list[tuple[Species, float]]:
        return bayes.posterior(
            self.species_list,
            self.state.observed,
            season=self.state.season,
            temperature=self.temperature,
        )

    def _observation_text(self, text: str) -> str:
        raw = " ".join([h["user"] for h in self.state.history[self.state.context_start:]] + [text])
        return f"结构化特征：{format_observed(self.state.observed)}\n用户原话：{raw}"

    def respond(self, text: str) -> Response:
        state = self.state
        text, corrected = rules.correct(text, state.observed)
        season = explicit_season(text)
        if season:
            state.set_season(season)
        features = self.extractor.extract(text) if text.strip(" ，,。") else {}
        if corrected or any(word in text for word in ("看错了", "更正", "改成")):
            state.context_start = len(state.history) + 1
            if not corrected:
                if features.get("colors") and not features.get("part_colors"):
                    state.observed.pop("part_colors", None)
                for key in ("colors", "behavior", "habitat", "marks"):
                    if features.get(key):
                        state.observed.pop(key, None)
            else:
                features.update(rules.extract(text))
        if features.get("vocalization"):
            state.observed.pop("vocalization", None)
            if "无声" in features["vocalization"]:
                actions = [a for a in state.observed.get("behavior", []) if a != "鸣叫"]
                if actions:
                    state.observed["behavior"] = actions
                else:
                    state.observed.pop("behavior", None)
        state.update(features)

        ranked = self._rank()

        # Optional LLM re-ranking of the deterministic top-K.
        llm_reasons: dict[str, str] = {}
        if self.rerank and self.reranker.available and ranked:
            rel = self.reranker.rerank(ranked, self._observation_text(text))
            if rel:
                llm_reasons = {sid: reason for sid, (_r, reason) in rel.items()}
                ranked = fuse(ranked, rel, self.reranker.lam)

        top = ranked[0] if ranked else None
        confidence = top[1] if top else 0.0

        candidates = []
        for s, p in ranked[:5]:
            reason = llm_reasons.get(s.id)
            if reason:
                candidates.append(Candidate(species=s, probability=p, reasons=[reason]))
            else:
                candidates.append(
                    Candidate(species=s, probability=p, reasons=_reasons(s, state.observed))
                )

        if not ranked:
            return Response(phase="unknown")

        if confidence >= self.confidence_threshold:
            return Response(
                phase="result", candidates=candidates, confidence=confidence
            )

        if state.turn >= self.max_turns:
            return Response(
                phase="result", candidates=candidates, confidence=confidence
            )

        dim = question.choose_dimension(
            self.species_list, state.observed, state.asked, season=state.season, ranked=ranked
        )
        qtext = question.build_question(dim, ranked)
        if qtext is None:
            return Response(
                phase="result", candidates=candidates, confidence=confidence
            )
        state.mark_asked(dim)
        return Response(
            phase="followup",
            candidates=candidates,
            question=qtext,
            question_dim=dim,
            confidence=confidence,
        )
