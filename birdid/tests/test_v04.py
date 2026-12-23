"""Offline acceptance tests for decisions, scoring, service limits and fallback."""
from concurrent.futures import ThreadPoolExecutor
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from birdid.api.store import SessionStore
from birdid.dialogue import Engine, State, Reranker
from birdid.eval.evaluate import CachedExtractor, main as evaluate, summarize
from birdid.extraction import rules
from birdid.extraction.llm_extractor import LLMExtractor
from birdid.knowledge import load_species
from birdid.limits import WindowLimit
from birdid.llm.client import DeepSeekClient
from birdid.llm.resilience import Circuit


@pytest.fixture
def birds():
    return load_species()


def test_only_prior_is_not_evidence(birds):
    eng = Engine(birds, rules, confidence_threshold=0, min_margin=0, rerank=False)
    for msg in ("冬天早上看到一只鸟", "没看清"):
        r = eng.respond(msg)
        assert r.phase == "followup" and r.question
        assert r.candidates == [] and r.confidence == 0
        eng.state.record_turn(msg, r.message)
    eng.load_state(State.from_dict(eng.state.to_dict()))
    r = eng.respond("不知道。")
    assert (r.phase, r.reason) == ("unknown", "skipped")
    assert not r.candidates and not r.question
    assert eng.respond("白色").candidates and eng.state.skips == 0


def test_tie_not_identified_even_with_lower_threshold(birds):
    pair = [birds[0], birds[0].model_copy(update={"id": "OTHER"})]
    eng = Engine(pair, rules, confidence_threshold=0.4, rerank=False)
    r = eng.respond("灰色鸽子大小，在树上")
    assert r.phase == "uncertain" and r.reason == "no_question"
    assert r.confidence == 0.5 and len(r.candidates) == 2


def test_turn_limit(birds):
    eng = Engine(birds, rules, max_turns=1, rerank=False)
    assert eng.respond("一只鸟").phase == "unknown"
    r = eng.respond("黑色的鸟")
    assert (r.phase, r.reason) == ("uncertain", "turn_limit")
    assert r.candidates and not r.question


def test_skip_no_llm(birds):
    eng = Engine(birds, Mock(), reranker=Mock())
    eng.state.observed = {"colors": ["黑"]}
    eng.respond("不记得了")
    r = eng.respond("没看清")
    assert r.phase == "uncertain" and r.reason == "skipped"
    eng.extractor.extract.assert_not_called()
    eng.reranker.rerank.assert_not_called()


def test_first_hit_can_be_lost():
    rows = [{"turns": [{"rank": 1, "recall15": True, "phase": "followup"},
                       {"rank": 3, "recall15": True, "phase": "identified"}]},
            {"turns": [{"rank": None, "recall15": False, "phase": "unknown"}]}]
    s = summarize(rows, "both")
    assert s["first_hit"]["top1"] == 1 and s["actual"]["top1"] == 0
    assert s["actual"]["avg_turns"] == 1.5
    assert s["actual"]["wrong_rate"] == 0.5
    assert s["actual"]["unknown_rate"] == 0.5
    assert s["actual"]["precision"] == 0
    assert summarize(rows[1:], "actual")["actual"]["precision"] is None


def test_offline_report(tmp_path, monkeypatch):
    monkeypatch.setattr(DeepSeekClient, "_create", Mock(side_effect=AssertionError))
    path = tmp_path / "summary.json"
    stats = evaluate(offline=True, legacy=True, report=path)
    doc = json.loads(path.read_text(encoding="utf8"))
    assert len(doc["cases"]) == 30
    assert doc["summary"] == stats
    assert stats["first"]["recall15"] >= 28
    assert stats["actual"]["top3"] >= 23
    assert all(c["turns"][-1]["phase"] != "followup" for c in doc["cases"])
    DeepSeekClient._create.assert_not_called()


def test_circuit_recovers_and_logs_no_content(caplog):
    now = [0]
    client = Mock(available=True)
    client.chat_json.side_effect = [TimeoutError("private-data")] * 3 + [{"colors": ["黄"]}]
    extractor = LLMExtractor(client)
    extractor.circuit = Circuit("extract", clock=lambda: now[0])
    for _ in range(4):
        assert extractor.extract("黑色secret") == {"colors": ["黑"]}
    assert client.chat_json.call_count == 3
    assert "stage=extract" in caplog.text and "elapsed_ms=" in caplog.text
    assert "circuit_open" in caplog.text and "TimeoutError" in caplog.text
    assert "private-data" not in caplog.text and "secret" not in caplog.text
    now[0] = 60
    assert extractor.extract("黑色") == {"colors": ["黄"]}
    assert client.chat_json.call_count == 4


def test_one_probe_after_cooldown():
    now = [0]
    circuit = Circuit("rerank", threshold=1, clock=lambda: now[0])
    assert not circuit.call(Mock(side_effect=TimeoutError), dict)
    now[0] = 60
    def probe():
        assert circuit.call(lambda: 1, lambda: 0) == 0
        return True
    assert circuit.call(probe, lambda: False)
    assert circuit.call(lambda: 1, lambda: 0) == 1


@pytest.mark.parametrize("invalid", [None, {"scores": []}, {"scores": {"1": float("nan")}}])
def test_invalid_rerank_preserves_deterministic_output(birds, invalid):
    client = Mock(available=True)
    client.chat_json.return_value = invalid
    reranker = Reranker(client)
    r = Engine(birds, rules, reranker=reranker).respond("黑色")
    assert r == Engine(birds, rules, rerank=False).respond("黑色")
    assert reranker.circuit.fallbacks == 1


def test_cache_skips_fallback_and_isolates_models(tmp_path):
    client = Mock(available=True, model="v1", base_url="https://example.org")
    client.chat_json.side_effect = [TimeoutError, {"colors": ["黄"]}, {"colors": ["红"]}]
    ext = CachedExtractor(LLMExtractor(client), cache_path=tmp_path/"cache")
    assert ext.extract("黑")["colors"] == ["黑"]
    assert ext.extract("黑")["colors"] == ["黄"]
    assert ext.extract("黑")["colors"] == ["黄"]
    client.model = "v2"
    assert ext.extract("黑")["colors"] == ["红"]


def test_budget_shared_between_extraction_and_reranking(monkeypatch, birds):
    sdk = Mock()
    monkeypatch.setattr("birdid.llm.client.OpenAI", sdk)
    client = DeepSeekClient(api_key="dummy", budget=WindowLimit(1))
    create = sdk.return_value.chat.completions.create
    msg = SimpleNamespace(content='{"colors":["黑"]}')
    create.return_value = SimpleNamespace(choices=[SimpleNamespace(message=msg)])
    engine = Engine(birds, LLMExtractor(client), reranker=Reranker(client))
    assert engine.respond("黑").candidates
    assert sdk.call_args.kwargs["max_retries"] == 0
    assert create.call_count == 1 and create.call_args.kwargs["max_tokens"] == 1024
    assert engine.reranker.circuit.fallbacks == 1
    assert engine.extractor.extract("白") == {"colors": ["白"]}


def test_sliding_window_parallel_and_expiry():
    clock = [0]
    limit = WindowLimit(3, clock=lambda: clock[0])
    with ThreadPoolExecutor(max_workers=8) as pool:
        waits = list(pool.map(limit.retry_after, ["test"]*20))
    assert waits.count(0) == 3 and waits.count(60) == 17
    assert limit.retry_after("other") == 0
    clock[0] = 59.2
    assert limit.retry_after("test") == 1
    clock[0] = 60
    assert limit.retry_after("test") == 0


@pytest.fixture
def api(tmp_path, monkeypatch):
    monkeypatch.setenv("BIRDID_DB", str(tmp_path/"api.db"))
    monkeypatch.setenv("BIRDID_ORIGINS", "https://birds.example")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "")
    from birdid.api import main
    monkeypatch.setattr(main, "STORE", SessionStore(tmp_path/"session.db"))
    monkeypatch.setattr(main, "EXTRACTOR", rules)
    monkeypatch.setattr(main, "RERANKER", SimpleNamespace(available=False))
    for key in ("NEW_LIMIT", "IP_LIMIT", "SESSION_LIMIT"):
        monkeypatch.setattr(main, key, WindowLimit(20))
    return main, TestClient(main.app)


def send(client, sid, msg):
    return client.post("/chat", json={"session_id": sid, "message": msg})


def test_http_conversation_and_history(api):
    _, c = api
    sid = c.post("/session/new").json()["session_id"]
    for msg, expected in [("看到一只鸟", "followup"), ("没看清", "followup"), ("不知道", "unknown")]:
        r = send(c, sid, msg).json()
        assert r["phase"] == expected and "shortlist" not in r
        assert r["candidates"] == []
    history = c.get("/session/" + sid).json()["history"]
    assert history[-1]["assistant"] == r["message"]
    assert send(c, sid, "灰色鸽子大小，在树上").json()["phase"] == "uncertain"


def test_http_limits_and_other_sessions(api, monkeypatch):
    main, c = api
    monkeypatch.setattr(main, "NEW_LIMIT", WindowLimit(2))
    monkeypatch.setattr(main, "SESSION_LIMIT", WindowLimit(1))
    sid, sid2 = [c.post("/session/new").json()["session_id"] for _ in range(2)]
    assert c.post("/session/new").status_code == 429
    assert send(c, sid, "   ").status_code == 422
    assert send(c, sid, "白"*501).status_code == 422
    assert send(c, sid, "白").status_code == 200
    rejected = send(c, sid, "白")
    assert rejected.status_code == 429 and int(rejected.headers["Retry-After"]) > 0
    assert c.get("/session/"+sid).json()["turn"] == 1
    assert send(c, sid2, "黑").status_code == 200
    monkeypatch.setattr(main, "IP_LIMIT", WindowLimit(0))
    assert send(c, sid, "白").status_code == 429
    assert c.get("/health").status_code == 200


def test_timeout_does_not_break_session(api, monkeypatch):
    main, c = api
    client = Mock(available=True)
    client.chat_json.side_effect = TimeoutError()
    monkeypatch.setattr(main, "EXTRACTOR", LLMExtractor(client))
    monkeypatch.setattr(main, "RERANKER", Reranker(client))
    for _ in range(4):
        sid = c.post("/session/new").json()["session_id"]
        assert send(c, sid, "一只黑鸟").json()["candidates"]
    assert client.chat_json.call_count == 6


def test_online_path_with_simulated_model(tmp_path, monkeypatch):
    from birdid.eval import evaluate as module

    monkeypatch.setenv("DEEPSEEK_API_KEY", "dummy")
    monkeypatch.setattr("birdid.llm.client.OpenAI", Mock())
    monkeypatch.setattr(module, "CACHE_PATH", tmp_path/"extract.json")
    monkeypatch.setattr(module, "RERANK_CACHE_PATH", tmp_path/"rerank.json")

    def simulate(self, prompt, temperature):
        if "scores" in prompt:
            return {"scores": {"1": 1, "2": 0}, "reasons": {"1": "test"}}
        return {"colors": ["灰"]}

    monkeypatch.setattr(DeepSeekClient, "chat_json", simulate)
    first = evaluate(legacy=True, max_turns=1, mode="actual")
    assert first["actual"]["avg_turns"] == 1
    assert json.loads(module.CACHE_PATH.read_text())
    assert json.loads(module.RERANK_CACHE_PATH.read_text())
    second = Mock(side_effect=AssertionError)
    monkeypatch.setattr(DeepSeekClient, "chat_json", second)
    assert first == evaluate(legacy=True, max_turns=1, mode="actual")
    second.assert_not_called()


def test_ip_block_before_inference(api, monkeypatch):
    main, c = api
    sid = c.post("/session/new").json()["session_id"]
    mock = Mock()
    monkeypatch.setattr(main, "IP_LIMIT", WindowLimit(0))
    monkeypatch.setattr(main, "EXTRACTOR", mock)
    assert send(c, sid, "白").status_code == 429
    mock.extract.assert_not_called()
    assert main.STORE.get(sid)["revision"] == 0


def test_session_revision_and_undo(api):
    main, c = api
    sid = c.post("/session/new").json()["session_id"]
    url = "/session/" + sid
    req = {"session_id": sid, "message": "黑白相间", "revision": 0}
    first = c.post("/chat", json=req).json()
    assert first["revision"] == 1 and "没看清" in first["choices"]
    assert c.post("/chat", json=req).status_code == 409
    assert c.delete(url + "?revision=0").status_code == 409
    assert c.post(url + "/undo?revision=0").status_code == 409
    key = next(k for k, v in first["observations"].items() if v == "白")
    edited = c.post("/chat", json={**req, "revision": 1, "remove": key}).json()
    assert main.STORE.get(sid)["observed"]["colors"] == ["黑"]
    assert c.get(url).json()["latest"] == edited
    restored = c.post(url + "/undo?revision=2").json()
    assert restored["latest"] == {**first, "revision": 3}
    assert restored["turn"] == len(restored["history"]) == 1
    empty = c.post(url + "/undo?revision=3").json()
    assert not empty["can_undo"] and not empty["latest"] and not empty["history"]
    assert c.delete(url + "?revision=4").is_success
    assert c.get(url).status_code == 404


def test_session_location_skip_and_expiry(api):
    main, c = api
    sid = c.post("/session/new").json()["session_id"]
    first = send(c, sid, "工字厅").json()
    assert "工字厅" in first["observations"].values()
    assert "没看清" in first["choices"]
    second = send(c, sid, "没看清").json()
    assert second["question"] != first["question"]
    main.STORE.ttl = -1
    expired = c.post("/session/new").json()["session_id"]
    assert send(c, expired, "白色").status_code == 404


def test_whole_color_edit_and_undo(api, monkeypatch):
    main, c = api
    sid = c.post("/session/new").json()["session_id"]
    first = send(c, sid, "黑白相间，麻雀大小，在树上").json()
    # Even an extractor that misses the new color must not leave the old one.
    monkeypatch.setattr(main, "EXTRACTOR", SimpleNamespace(extract=lambda text: {}))
    edited = send(c, sid, "看错了，其实是黄色").json()
    obs = main.STORE.get(sid)["observed"]
    assert obs["colors"] == ["黄"] and obs["size"] == "小型"
    assert "树林" in obs["habitat"]
    assert set(edited["observations"].values()).isdisjoint({"黑", "白"})
    assert c.get("/session/" + sid).json()["latest"] == edited
    restored = c.post(f"/session/{sid}/undo?revision=2").json()
    assert restored["latest"] == {**first, "revision": 3}
    assert set(main.STORE.get(sid)["observed"]["colors"]) == {"黑", "白"}


def test_whole_color_edit_clears_color_marks_only():
    from birdid.dialogue import Engine
    engine = Engine([], rules, rerank=False)
    engine.respond("黑白相间，嘴黑色，白眼圈，长尾巴")
    engine.respond("刚才看错了，其实是黄色的。")
    assert engine.state.observed == {"colors": ["黄"], "marks": ["长尾"]}
    assert rules.replacement_colors("看错了，肚子是黄色") is None


def test_cue_feedback_and_undo(api):
    main, client = api
    sid = client.post("/session/new").json()["session_id"]
    first = send(client, sid, "扇形羽冠").json()
    assert any(row["label"] == "扇形羽冠" and row["status"] == "相符"
               for row in first["candidates"][0]["evidence"])
    second = send(client, sid, "没有扇形羽冠").json()
    assert "未见扇形羽冠" in second["observations"].values()
    assert "羽冠" not in second["observations"].values()
    restored = client.post(f"/session/{sid}/undo?revision=2").json()
    assert restored["latest"] == {**first, "revision": 3}
    response = client.post("/chat", json={"session_id":sid, "message":"扇形羽冠",
                                          "remove":"cues:0", "revision":3}).json()
    assert "羽冠" not in response["observations"].values()
    assert "cues" not in main.STORE.get(sid)["observed"]


def test_generic_small_bird_refinement(api):
    main, client = api
    sid = client.post("/session/new").json()["session_id"]
    first = send(client, sid, "黄绿色小鸟，翅膀上有浅色横纹，在树叶间跳").json()
    assert first["question"].startswith("和麻雀相比")
    send(client, sid, "差不多大")
    assert main.STORE.get(sid)["observed"]["size"] == "小型"
