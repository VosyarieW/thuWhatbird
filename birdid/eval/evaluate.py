"""P3 evaluation harness.

Two modes:
  - single-turn: first-guess top-1 / top-3 / MRR (no follow-ups)
  - multi-turn : adaptive follow-ups, measured by success rate and turns to
                 converge, using a feature-oracle "user" that answers each
                 question from the ground-truth species' own features.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from birdid.knowledge import load_species
from birdid.extraction import rules
from birdid.extraction.llm_extractor import LLMExtractor, PROMPT as LLM_PROMPT
from birdid.dialogue import Engine

SIZE_ANSWERS = {"微型": "很小，比麻雀还小", "小型": "麻雀那么大", "中型": "鸽子那么大", "大型": "乌鸦那么大"}

CACHE_PATH = Path(__file__).parent / ".extract_cache.json"
RERANK_CACHE_PATH = Path(__file__).parent / ".rerank_cache.json"


class CachedReranker:
    """Persist rerank results keyed by (observation, candidate order)."""

    def __init__(self, inner, cache_path=RERANK_CACHE_PATH, cache=None):
        self.inner = inner
        self.cache_path = Path(cache_path)
        if cache is not None:
            self._cache = cache
        else:
            self._cache = {}
            if self.cache_path.exists():
                self._cache = json.loads(self.cache_path.read_text(encoding="utf-8"))

    @property
    def available(self):
        return self.inner.available

    @property
    def lam(self):
        return self.inner.lam

    @property
    def top_k(self):
        return self.inner.top_k

    def _key(self, ranked, observation_text):
        payload = (observation_text, tuple(s.id for s, _ in ranked))
        return hashlib.sha1(
            json.dumps(payload, ensure_ascii=False).encode("utf-8")
        ).hexdigest()

    def rerank(self, ranked, observation_text):
        k = self._key(ranked, observation_text)
        if k in self._cache:
            return self._cache[k]
        result = self.inner.rerank(ranked, observation_text)
        self._cache[k] = result
        return result

    def save(self):
        self.cache_path.write_text(
            json.dumps(self._cache, ensure_ascii=False, indent=2), encoding="utf-8"
        )


class CachedExtractor:
    """Wraps an extractor and persists results keyed by (prompt + text).

    Makes eval numbers reproducible across runs and lets us A/B the scorer
    while holding extraction constant. Changing the prompt invalidates old keys.
    """

    def __init__(self, inner, cache_path=CACHE_PATH, prompt=""):
        self.inner = inner
        self.cache_path = Path(cache_path)
        self.prompt = prompt
        self._cache = {}
        if self.cache_path.exists():
            self._cache = json.loads(self.cache_path.read_text(encoding="utf-8"))

    def _key(self, text):
        return hashlib.sha1((self.prompt + "\n" + text).encode("utf-8")).hexdigest()

    def extract(self, text):
        k = self._key(text)
        if k in self._cache:
            return self._cache[k]
        result = self.inner.extract(text)
        self._cache[k] = result
        return result

    def save(self):
        self.cache_path.write_text(
            json.dumps(self._cache, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    @property
    def available(self):
        return getattr(self.inner, "available", True)


def oracle_answer(dim: str, species) -> str:
    f = species.features
    if dim == "size":
        return SIZE_ANSWERS.get(f.size, "中等大小")
    if dim == "colors":
        if f.colors:
            return "主要是" + "和".join(f.colors) + "色的"
        return "颜色记不清了"
    if dim == "behavior":
        if f.behavior:
            return "、".join(f.behavior[:2])
        return "没特别注意"
    if dim == "habitat":
        if f.habitat:
            return "在" + f.habitat[0] + "看到的"
        return "在户外"
    if dim == "vocalization":
        return "会叫" if "鸣叫" in (f.behavior or []) else "没注意叫声"
    if dim == "time":
        return "白天"
    return "记不清了"


def make_extractor():
    llm = LLMExtractor()
    if llm.available:
        return CachedExtractor(llm, prompt=LLM_PROMPT)
    return rules


def main(extractor=None, temperature=0.6, max_turns=6, offline=False, legacy=False, season=None):
    if offline:
        extractor = rules
    extractor = extractor or make_extractor()
    species = load_species()
    by_name = {s.name_cn: s for s in species}

    # Shared rerank cache so both engines reuse (and save once).
    rerank_cache = {}
    if RERANK_CACHE_PATH.exists():
        rerank_cache = json.loads(RERANK_CACHE_PATH.read_text(encoding="utf-8"))

    def _wrap(eng):
        if offline:
            eng.rerank = False
        elif getattr(eng.reranker, "available", False):
            eng.reranker = CachedReranker(eng.reranker, cache=rerank_cache)
        return eng

    testset = json.loads(
        (Path(__file__).parent / "testset.json").read_text(encoding="utf-8")
    )
    if legacy:
        testset = testset[:30]
    missing = {c["expected"] for c in testset} - by_name.keys()
    if missing:
        raise ValueError(f"未收录的物种 {missing}")
    total = len(testset)

    # ---- single-turn ----
    eng = _wrap(Engine(species, extractor=extractor, confidence_threshold=0.99, temperature=temperature))
    top1 = top3 = 0
    mrr = 0.0
    for case in testset:
        eng.reset()
        eng.state.set_season(season)
        resp = eng.respond(case["desc"])
        names = [c.species.name_cn for c in resp.candidates]
        rank = names.index(case["expected"]) + 1 if case["expected"] in names else None
        top1 += rank == 1
        top3 += rank is not None and rank <= 3
        mrr += (1.0 / rank) if rank else 0.0

    print(f"== 单轮（首猜）==")
    print(f"  用例 {total} 条")
    print(f"  top-1: {top1}/{total} = {top1/total:.0%}")
    print(f"  top-3: {top3}/{total} = {top3/total:.0%}")
    print(f"  MRR:   {mrr/total:.3f}")

    # ---- multi-turn ----
    print(f"\n== 多轮追问收敛（最多 {max_turns} 轮，oracle 用户按标准特征回答）==")
    eng = _wrap(Engine(species, extractor=extractor, confidence_threshold=0.7, temperature=temperature))
    success = 0
    success3 = 0
    turns_list = []
    rows = []
    for case in testset:
        eng.reset()
        eng.state.set_season(season)
        expected = case["expected"]
        text = case["desc"]
        final_rank = None
        first_top1_prob = None
        turns = 0
        hit = False
        for _ in range(max_turns):
            resp = eng.respond(text)
            eng.state.record_turn(text, "")
            turns += 1
            probs = [(c.species.name_cn, c.probability) for c in resp.candidates]
            if first_top1_prob is None:
                first_top1_prob = probs[0][1] if probs else 0.0
            names = [n for n, _ in probs]
            rank = names.index(expected) + 1 if expected in names else None
            final_rank = rank
            if rank == 1:
                hit = True
                final_rank = 1
                break
            if resp.phase == "result" or resp.question is None:
                final_rank = rank
                break
            text = oracle_answer(resp.question_dim, by_name[expected])
        if final_rank is None:
            final_rank = len(probs) + 1 if probs else None
        if hit:
            success += 1
            turns_list.append(turns)
        if final_rank is not None and final_rank <= 3:
            success3 += 1
        rows.append((case["desc"], expected, hit, turns, final_rank))

    print(f"  收敛成功率(top-1): {success}/{total} = {success/total:.0%}")
    print(f"  收敛成功率(top-3): {success3}/{total} = {success3/total:.0%}")
    if turns_list:
        print(f"  平均收敛轮数: {sum(turns_list)/len(turns_list):.1f}")
    print()
    for desc, exp, hit, turns, rank in rows:
        mark = "OK" if hit else "--"
        print(f"  [{mark}] {desc} -> {exp}  轮数={turns} 最终排名={rank}")

    if isinstance(extractor, CachedExtractor):
        extractor.save()
        print(f"\n[extract cache saved to {extractor.cache_path}]")

    # Save the last wrapped reranker's cache (both engines share the same file).
    if isinstance(eng.reranker, CachedReranker):
        eng.reranker.save()
        print(f"[rerank cache saved to {eng.reranker.cache_path}]")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true", help="仅规则，禁用重排")
    parser.add_argument("--legacy", action="store_true", help="仅原始 30 条")
    parser.add_argument("--season", choices=list("春夏秋冬"), help="固定季节，默认中性")
    main(**vars(parser.parse_args()))
