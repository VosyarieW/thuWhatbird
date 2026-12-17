"""Score the app's stopping decisions and the historical first-hit metric separately."""
import argparse
import hashlib
import json
import sys
from copy import deepcopy
from pathlib import Path

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from birdid.knowledge import load_species
from birdid.extraction import rules
from birdid.extraction.llm_extractor import LLMExtractor, PROMPT as LLM_PROMPT
from birdid import __version__
from birdid.dialogue import Engine, Reranker
from birdid.dialogue.reranker import RERANK_PROMPT, species_profile


def cache_key(client, *parts):
    payload = [__version__, client.model, client.base_url, *parts]
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False).encode()).hexdigest()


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
        profiles = [(s.id, species_profile(s)) for s, _ in ranked[:self.top_k]]
        return cache_key(self.inner.client, RERANK_PROMPT, observation_text, profiles)

    def rerank(self, ranked, observation_text):
        k = self._key(ranked, observation_text)
        if k in self._cache:
            return self._cache[k]
        before = self.inner.circuit.fallbacks
        result = self.inner.rerank(ranked, observation_text)
        if self.inner.circuit.fallbacks == before:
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
        return cache_key(self.inner.client, self.prompt, text)

    def extract(self, text):
        k = self._key(text)
        if k in self._cache:
            return self._cache[k]
        before = self.inner.circuit.fallbacks
        result = self.inner.extract(text)
        if self.inner.circuit.fallbacks == before:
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
    # A brief sighting may not show detailed colors. Do not reveal new
    # profile fields to the engine just because it can now ask about them.
    if dim.startswith("part:"):
        return "没看清"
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


def play(engine, case, target, season, first_hit_only=False, diagnostics=False):
    """The expected species drives the simulated answers, never the app's decision."""
    engine.reset()
    engine.state.set_season(season)
    text = case["desc"]
    trace = []
    while True:
        response = engine.respond(text)
        engine.state.record_turn(text, response.message)
        ids = [c.species.id for c in response.candidates]
        rank = ids.index(target.id) + 1 if target.id in ids else None
        trace.append(dict(rank=rank, recall15=target.id in response.shortlist,
                          phase=response.phase, reason=response.reason,
                          score=response.confidence, first=ids[0] if ids else None))
        if diagnostics:
            # Save a snapshot: later corrections can mutate nested features in place.
            trace[-1].update(
                input=text, observed=deepcopy(engine.state.observed), season=engine.state.season,
                question=response.question, question_dim=response.question_dim,
                shortlist=list(response.shortlist),
                candidates=[{"id": c.species.id, "name": c.species.name_cn,
                             "score": c.probability} for c in response.candidates],
            )
        if response.phase != "followup" or (first_hit_only and rank == 1):
            break
        if len(trace) >= engine.max_turns:
            raise RuntimeError("Engine did not enforce its turn limit")
        text = oracle_answer(response.question_dim, target)
    return {**case, "turns": trace}


def summarize(rows, mode):
    """rank is observed in the five UI candidates, recall15 before model fusion."""
    n = len(rows)
    summary = {"count": n}
    for name in ("first", "first_hit", "actual"):
        if name != "first" and mode not in ("both", name):
            continue
        points = []
        for row in rows:
            turns = row["turns"]
            end = len(turns)
            if name == "first":
                end = 1
            elif name == "first_hit":
                end = next((i for i, t in enumerate(turns, 1) if t["rank"] == 1), end)
            points.append((end, turns[end-1]))
        stats = {
            "top1": sum(t["rank"] == 1 for _, t in points),
            "top3": sum(t["rank"] is not None and t["rank"] <= 3 for _, t in points),
            "recall15": sum(t["recall15"] for _, t in points),
            "mrr5": sum(1 / t["rank"] for _, t in points if t["rank"]) / n,
            "avg_turns": sum(i for i, _ in points) / n,
        }
        if name == "actual":
            for phase in ("identified", "unknown", "uncertain"):
                stats[phase] = sum(t["phase"] == phase for _, t in points)
            decided = stats["identified"]
            errors = sum(t["phase"] == "identified" and t["rank"] != 1 for _, t in points)
            stats.update(wrong=errors, wrong_rate=errors/n, unknown_rate=stats["unknown"]/n,
                         abstention_rate=(n-decided)/n, coverage=decided/n,
                         precision=(decided-errors)/decided if decided else None)
        summary[name] = stats
    return summary


def main(offline=False, legacy=False, season=None, mode="both", report=None, max_turns=10,
         diagnostics=False):
    if diagnostics and (not report or mode == "first_hit"):
        raise ValueError("诊断需要 --report，且须按引擎实际停止评测")
    species = load_species()
    by_name = {s.name_cn: s for s in species}
    dataset = Path(__file__).with_name("testset.json").read_bytes()
    tests = json.loads(dataset)
    if legacy:
        tests = tests[:30]
    missing = {c["expected"] for c in tests} - by_name.keys()
    if missing:
        raise ValueError(f"未收录的物种 {missing}")
    llm = None if offline else LLMExtractor()
    online = bool(llm and llm.available)
    extractor = CachedExtractor(llm, cache_path=CACHE_PATH, prompt=LLM_PROMPT) if online else rules
    reranker = CachedReranker(Reranker(llm.client), cache_path=RERANK_CACHE_PATH) if online else None
    engine = Engine(species, extractor, rerank=online, reranker=reranker, max_turns=max_turns)
    rows = [play(engine, case, by_name[case["expected"]], season, mode == "first_hit", diagnostics)
            for case in tests]
    fallbacks = 0
    if online:
        for wrapper in (extractor, reranker):
            wrapper.save()
            fallbacks += wrapper.inner.circuit.fallbacks
    config = dict(version=__version__, model=llm.client.model if online else "offline",
                  season=season, mode=mode, legacy=legacy, max_turns=max_turns,
                  threshold=engine.confidence_threshold, margin=engine.min_margin,
                  max_skips=engine.max_skips, temperature=engine.temperature,
                  rerank_top_k=engine.reranker.top_k, rerank_lam=engine.reranker.lam,
                  fallbacks=fallbacks, dataset_sha256=hashlib.sha256(dataset).hexdigest())
    summary = summarize(rows, mode)
    if diagnostics:
        from birdid.eval.diagnostics import diagnose
        summary["diagnostics"] = diagnose(rows)
        for case in rows:
            case["expected_id"] = by_name[case["expected"]].id
    print(f"模型 {config['model']}  降级 {fallbacks} 次  季节 {season or '中性'}  共 {len(rows)} 条，模拟回答")
    for key, label in (("first", "首轮"), ("first_hit", "首次命中即停"), ("actual", "引擎自行停止")):
        if key not in summary:
            continue
        s = summary[key]
        print(f"{label}: Top-1 {s['top1']}/{len(rows)}  Top-3 {s['top3']}/{len(rows)}  "
              f"重排前 Recall@15 {s['recall15']}/{len(rows)}  MRR@5 {s['mrr5']:.3f}  "
              f"平均 {s['avg_turns']:.2f} 轮")
        if key == "actual":
            precision = f"{s['precision']:.1%}" if s['precision'] is not None else "无定论样例"
            print(f"定论 {s['identified']}（覆盖 {s['coverage']:.1%}，准确率 {precision}），"
                  f"错误定论 {s['wrong']}（占全部 {s['wrong_rate']:.1%}），"
                  f"候选待确认 {s['uncertain']}，无法识别 {s['unknown']}，"
                  f"总拒答率 {s['abstention_rate']:.1%}")
    if report:
        Path(report).write_text(json.dumps(dict(config=config, summary=summary, cases=rows),
                                          ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true", help="仅规则，禁用重排")
    parser.add_argument("--legacy", action="store_true", help="仅原始 30 条")
    parser.add_argument("--season", choices=list("春夏秋冬"), help="默认季节中性，显式描述可覆盖")
    parser.add_argument("--mode", choices=("actual", "first_hit", "both"), default="both")
    parser.add_argument("--report", type=Path, help="输出 JSON 配置、汇总与逐轮明细")
    parser.add_argument("--diagnostics", action="store_true",
                        help="附加特征、提问、排名及分组诊断，需配合 --report")
    parser.add_argument("--max-turns", type=int, default=10)
    args = parser.parse_args()
    if args.max_turns < 1:
        parser.error("--max-turns 必须为正整数")
    if args.diagnostics and (not args.report or args.mode == "first_hit"):
        parser.error("--diagnostics 需要 --report，且不支持 --mode first_hit")
    main(**vars(args))
