"""Dialogue orchestration: extract -> score -> decide (answer vs follow-up)."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Literal

from ..domain import bayes, question, fieldmarks
from ..domain.species import Species
from .reranker import Reranker, format_observed, fuse
from .state import State, observation_date
from . import compare, evidence as details
from ..extraction import rules
from .. import campus


@dataclass
class Candidate:
    species: Species
    probability: float
    reasons: list[str] = field(default_factory=list)


Phase = Literal["followup", "identified", "uncertain", "unknown"]
SKIPS = {"没看清", "没有看清", "没看清楚", "没看到", "不知道", "我不知道", "不清楚",
         "记不清", "记不清了", "不记得", "不记得了", "没注意", "没特别注意", "不确定", "跳过"}
EVIDENCE = ("cues", "size", "colors", "part_colors", "behavior", "habitat", "marks")


@dataclass
class Response:
    phase: Phase
    candidates: list[Candidate] = field(default_factory=list)
    question: str | None = None
    question_dim: str | None = None
    confidence: float = 0.0
    reason: str = ""
    # Pre-fusion shortlist for evaluation only. Never exposed by the HTTP API.
    tips: list[str] = field(default_factory=list)
    shortlist: tuple[str, ...] = ()

    @property
    def message(self) -> str:
        if self.phase == "followup":
            return self.question or ""
        if self.phase == "identified":
            return f"最可能是{self.candidates[0].species.name_cn}。可以对照图鉴里的特征确认。"
        if self.phase == "uncertain":
            if self.tips:
                return "目前还分不清这几种鸟。下次重点观察" + "、".join(self.tips) + "。"
            return "目前还分不清这几种鸟。可以对照候选图鉴，或补充嘴、尾巴等特征。"
        return "线索还不够，暂时无法识别。想起颜色、大小或动作后，可以继续补充。"


def _reasons(species: Species, observed: dict) -> list[str]:
    reasons = ["关键特征：" + key for key in observed.get("cues", [])
               if fieldmarks.CUES[key].supports(species)]
    f = species.features
    if observed.get("colors") and f.colors:
        overlap = set(f.colors) & set(observed["colors"])
        if overlap:
            reasons.append(f"颜色匹配 {''.join(sorted(overlap))}")
    if observed.get("part_colors") and f.part_colors:
        matched = [
            p for p, c in observed["part_colors"].items()
            if p in f.part_colors and (c in f.part_colors[p] or set(c) == set(f.part_colors[p]))
        ]
        if matched:
            reasons.append(f"部位颜色匹配 {'、'.join(details.NAMES.get(k, '局部') for k in matched)}")
    if observed.get("marks") and f.marks:
        if any(
            um in sm or sm in um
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


def detail_question(ranked, state):
    """One extra observable distinction when broad questions have run out."""
    if any(dim.startswith("part:") for dim in state.asked):
        return None, None
    for part in ("beak", "head", "tail", "wing"):
        label = details.PARTS[part]
        if part in state.observed.get("part_colors", {}):
            continue
        colors = [bird.features.part_colors.get(part) for bird, _ in ranked[:3]]
        if len(set(colors)) > 1 and all(colors):
            state.pending_part = label
            return "part:" + part, f"还能看清它的{label}是什么颜色吗？（没看清可以跳过）"
    return None, None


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
        min_margin: float = 0.10,
        max_skips: int = 2,
    ):
        self.species_list = species_list
        self.extractor = extractor
        self.confidence_threshold = confidence_threshold
        self.max_turns = max_turns
        self.min_margin = min_margin
        self.max_skips = max_skips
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
            log_adjustments=compare.adjustments(self.state),
        )

    def _confirmed_without_photo(self, species_id):
        ranked = bayes.posterior(self.species_list, self.state.observed, self.state.season,
                                 self.temperature)
        first, score = ranked[0]
        runner_up = ranked[1][1] if len(ranked) > 1 else 0.0
        return (first.id == species_id and score >= self.confidence_threshold
                and score - runner_up >= self.min_margin)

    def _observation_text(self, text: str) -> str:
        start = max(self.state.context_start, len(self.state.history) - self.max_turns)
        raw = " ".join([campus.split_location(h["user"])[0] for h in self.state.history[start:]
                        if not compare.is_feedback(h["user"])] + [text])
        return f"结构化特征：{format_observed(self.state.observed)}\n用户原话：{raw}"

    def respond(self, text: str) -> Response:
        state = self.state
        if state.history and state.history[-1]["assistant"].startswith("和麻雀相比"):
            text = {"更小": "比麻雀还小", "差不多": "麻雀大小", "差不多大": "麻雀大小",
                    "一样大": "麻雀大小"}.get(text.strip(" 。"), text)
        photo = compare.feedback(text, state)
        if state.pending_part == "尾下" and text.strip() in ("鲜红", "鲜红色"):
            text = "红色"
        if state.pending_part and re.fullmatch("[黑白灰褐棕红橙黄绿蓝紫]{1,2}色?[的。]?", text.strip()):
            text = state.pending_part + text.strip()
        state.pending_part = ""
        text, places = campus.split_location(text)
        if places:
            state.places = places
        original = text
        text, positive, negative = fieldmarks.parse(text)
        text, corrected = rules.correct(text, state.observed)
        season, month = observation_date(text)
        if season:
            state.set_season(season)
            state.month = month
        clean = text.strip(" ，,。！？!?…")
        skipped = clean in SKIPS
        state.skips = state.skips + 1 if skipped else 0
        location_only = places and not re.sub(
            r"清华大学[-－]?|附近|那里|这里|那边|楼下|看到|看见|发现|一只|[在我了有的鸟旁边刚才，。 ]", "", clean)
        replacement = rules.replacement_colors(text) if not corrected else None
        if replacement:
            # Explicit color-only edits must not depend on probabilistic extraction.
            features = {"colors": replacement}
            marks = [m for m in state.observed.get("marks", []) if not rules.extract(m).get("colors")]
            if marks:
                state.observed["marks"] = marks
            else:
                state.observed.pop("marks", None)
        elif clean and not photo and not skipped and not location_only:
            features = self.extractor.extract(text)
            if self.extractor is not rules:
                features = rules.supplement(text, features)
        else:
            features = {}
        if replacement or corrected or any(word in original for word in ("看错了", "更正", "改成")):
            state.observed.pop("cues", None)
            state.observed.pop("denied", None)
            state.preference = {}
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
        fieldmarks.update(state.observed, positive, negative)
        if negative:
            fieldmarks.remove_related_marks(state.observed, negative)
            state.context_start = len(state.history) + 1
        if (features.get("size") == "偏小" and state.observed.get("size")
                and not corrected and not any(w in text for w in ("看错", "更正", "改成"))):
            features.pop("size")
        state.update(features)

        ranked = self._rank()
        evidence = any(state.observed.get(key) for key in EVIDENCE)
        shortlist = tuple(s.id for s, _ in ranked[:15]) if evidence else ()

        # Optional LLM re-ranking of the deterministic top-K.
        llm_reasons: dict[str, str] = {}
        if self.rerank and not photo and evidence and not skipped and self.reranker.available and ranked:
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
                candidates.append(Candidate(species=s, probability=p, reasons=[details.chinese(reason)]))
            else:
                candidates.append(
                    Candidate(species=s, probability=p, reasons=_reasons(s, state.observed))
                )

        if not ranked:
            return Response(phase="unknown", reason="no_candidates")

        # Never present a bare frequency or season prior as a sighting.
        if not evidence:
            candidates, confidence = [], 0.0
        state.shown = [c.species.id for c in candidates[:3]]
        for candidate in candidates:
            if state.preference.get(candidate.species.id, 0) > 0:
                candidate.reasons.insert(0, "你选择了这张参考图")
        common = dict(candidates=candidates, confidence=confidence, shortlist=shortlist)
        second = ranked[1][1] if len(ranked) > 1 else 0.0
        # A distinctive mark unsupported by the leading profile needs confirmation.
        marks = state.observed.get("marks", [])
        supported = all(any(bayes._mark_similarity(m, ref) >= 0.5
                            for ref in top[0].features.marks) for m in marks)
        supported = supported and fieldmarks.supported(top[0], state.observed)
        if (evidence and not photo and not negative and supported and not skipped
                and confidence >= self.confidence_threshold and confidence - second >= self.min_margin):
            # A photo must never be the deciding evidence. New field observations
            # can still settle the ID if the unassisted ranking independently agrees.
            if not state.preference or (features and self._confirmed_without_photo(top[0].id)):
                return Response(phase="identified", reason="threshold", **common)

        if state.skips >= self.max_skips:
            reason = "skipped"
        elif state.turn + 1 >= self.max_turns:
            reason = "turn_limit"
        else:
            # “小鸟” can be a generic noun. Keep the weak cue, but allow
            # one concrete comparison if size separates the leading candidates.
            clarify_size = (features.get("size") == "偏小" and "小鸟" in text
                            and not re.search("很小|小小的|偏小", text))
            known = state.observed.copy()
            if clarify_size:
                known.pop("size", None)
            dim = question.choose_dimension(
                self.species_list, known, state.asked, season=state.season, ranked=ranked
            )
            qtext = question.build_question(dim, ranked, state.observed)
            if clarify_size and dim == "size":
                qtext = "和麻雀相比，它更小、差不多大，还是接近鸽子或乌鸦大小？"
            if (state.places and not question.known_position(state.observed)
                    and "habitat" not in state.observed and "habitat" not in state.asked
                    and not skipped and (not evidence or question.distinguishes("habitat", ranked))):
                dim, qtext = "habitat", campus.ask(state.places)
            elif evidence and not skipped:
                pair_dim, pair_text = fieldmarks.detail(ranked, state)
                if not pair_text and (photo or not qtext):
                    pair_dim, pair_text = compare.difference(ranked, state)
                if pair_text:
                    dim, qtext = pair_dim, pair_text
            if (not qtext and evidence and not skipped
                    and (not state.history or state.history[-1]["user"].strip("。 ") not in SKIPS)):
                dim, qtext = detail_question(ranked, state)
            if qtext:
                state.mark_asked(dim)
                return Response(phase="followup", question=qtext, question_dim=dim,
                                reason="need_evidence", **common)
            reason = "no_question"
        tips = details.suggestions(candidates, state.observed, state.asked) if evidence else []
        return Response(phase="uncertain" if evidence else "unknown", reason=reason, tips=tips, **common)
