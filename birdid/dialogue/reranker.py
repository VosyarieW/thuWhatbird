"""LLM re-ranking of the deterministic top-K candidates.

The deterministic posterior gives reproducible probabilities over all species.
The LLM then reads the user's full observation against the top-K candidates'
profiles (including free-text marks / voice) and returns a relevance score per
candidate. Those scores are fused with the deterministic distribution via
``lam`` so probabilities stay a code-computed, sum-to-1 distribution.
"""
from __future__ import annotations

import math

from ..domain.species import Species
from ..llm.resilience import Circuit
from ..llm import DeepSeekClient


def species_profile(s: Species) -> str:
    f = s.features
    parts = [
        f"名称：{s.name_cn}（{s.name_sci}）",
        f"体型：{f.size}" if f.size else "",
        f"主色：{'、'.join(f.colors)}" if f.colors else "",
        f"行为：{'、'.join(f.behavior)}" if f.behavior else "",
        f"栖息：{'、'.join(f.habitat)}" if f.habitat else "",
        f"叫声：{f.voice}" if f.voice else "",
        f"特征：{'、'.join(f.marks)}" if f.marks else "",
        f"居留：{s.residency}" if s.residency else "",
    ]
    return "；".join(p for p in parts if p)


def format_observed(observed: dict) -> str:
    parts = []
    if observed.get("colors"):
        parts.append(f"主色 {''.join(observed['colors'])}")
    if observed.get("part_colors"):
        pc = "、".join(f"{p}={c}" for p, c in observed["part_colors"].items())
        parts.append(f"部位色 {pc}")
    if observed.get("size"):
        parts.append(f"体型 {observed['size']}")
    if observed.get("behavior"):
        parts.append(f"行为 {''.join(observed['behavior'])}")
    if observed.get("habitat"):
        parts.append(f"栖息 {''.join(observed['habitat'])}")
    if observed.get("marks"):
        parts.append(f"特征 {''.join(observed['marks'])}")
    return "；".join(parts) if parts else "（无）"


RERANK_PROMPT = """你是观鸟专家。用户描述了一只鸟，下面是按规则初步筛选的候选鸟种及其档案。请根据用户观察与候选特征的吻合程度，为每个候选打分。

用户的观察：
{observation}

候选鸟种：
{candidates}

请特别注意用户提到的具体部位颜色、叫声、辨识特征（如"长尾巴""黄嘴""有冠""啄木""长腿"）是否与该鸟种吻合。

只输出 JSON：
{{"scores": {{"1": 0.92, "2": 0.55}}, "reasons": {{"1": "一句理由", "2": "一句理由"}}}}
其中键是候选编号，scores 是 0~1 的相关性得分，reasons 是一句简短理由。只输出 JSON，不要其他文字。"""


class Reranker:
    def __init__(self, client: DeepSeekClient | None = None, lam: float = 0.5, top_k: int = 15):
        self.client = client or DeepSeekClient()
        self.lam = lam
        self.top_k = top_k
        self.circuit = Circuit("rerank")

    @property
    def available(self) -> bool:
        return self.client.available

    def rerank(
        self,
        ranked: list[tuple[Species, float]],
        observation_text: str,
    ) -> dict[str, tuple[float, str]]:
        """Return {species_id: (relevance, reason)} for the top-K candidates."""
        top = ranked[: self.top_k]
        if not top or not self.available:
            return {}

        lines = []
        for i, (s, _p) in enumerate(top, 1):
            lines.append(f"{i}. {species_profile(s)}")
        prompt = RERANK_PROMPT.format(
            observation=observation_text, candidates="\n".join(lines)
        )
        return self.circuit.call(lambda: self._score(prompt, top), dict)

    def _score(self, prompt, top):
        data = self.client.chat_json(prompt, temperature=0.0)
        scores = data["scores"]
        reasons = data.get("reasons", {})
        if not isinstance(scores, dict) or not isinstance(reasons, dict):
            raise ValueError("Invalid ranking format")
        result: dict[str, tuple[float, str]] = {}
        for i, (s, _p) in enumerate(top, 1):
            key = str(i)
            r = scores.get(key)
            if type(r) in (int, float) and math.isfinite(r):
                r = max(0.0, min(1.0, float(r)))
            else:
                continue
            result[s.id] = (r, str(reasons.get(key, "")))
        if not result:
            raise ValueError("No usable scores")
        return result


def fuse(
    p_det: list[tuple[Species, float]],
    relevance: dict[str, tuple[float, str]],
    lam: float,
) -> list[tuple[Species, float]]:
    """Blend LLM relevance into the deterministic posterior, keeping sum = 1.

    Within the reranked subset, probability mass is re-distributed between the
    deterministic likelihood and the LLM relevance; the subset's total mass is
    preserved, and non-reranked species keep their deterministic mass.
    """
    if not relevance:
        return p_det
    lam = max(0.0, min(1.0, lam))
    top_ids = set(relevance.keys())
    M = sum(p for s, p in p_det if s.id in top_ids)
    if M <= 0:
        return p_det

    q = {sid: r for sid, (r, _) in relevance.items()}
    qsum = sum(q.values())
    if qsum <= 0:
        return p_det

    result = []
    for s, p in p_det:
        if s.id in top_ids:
            p_norm = p / M
            p_llm = q[s.id] / qsum
            blended = lam * p_norm + (1 - lam) * p_llm
            result.append((s, blended * M))
        else:
            result.append((s, p))
    result.sort(key=lambda x: x[1], reverse=True)
    return result
