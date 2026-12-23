import json

from birdid.dialogue import Engine, State, compare
from birdid.eval.monthly import build
from birdid.extraction import rules
from birdid.knowledge import load_species


def test_rebuild_months():
    weights, mapping = build()
    assert len(mapping) == 153 and len(weights) == 138
    assert weights == compare.MONTHLY
    assert all(len(v) == 12 and min(v) >= -.20 and max(v) <= .25 for v in weights.values())
    assert not next(r for r in mapping if r[1] == "大山雀")[3]
    assert len(build(2025)[0]) == 138


def test_month_opt_in(monkeypatch):
    e = Engine(load_species(), rules, rerank=False)
    assert not e.respond("12月").candidates
    monkeypatch.delenv("BIRDID_MONTHLY", raising=False)
    assert not compare.adjustments(e.state)
    monkeypatch.setenv("BIRDID_MONTHLY", "1")
    assert compare.adjustments(e.state) == {k: v[11] for k, v in compare.MONTHLY.items()}
    e.respond("3月")
    assert State.from_dict(e.state.to_dict()).month == 3
    e.respond("冬天")
    assert not compare.adjustments(e.state)
    assert not State.from_dict({}).shown


def test_visual_feedback_round_trip():
    e = Engine(load_species(), rules, rerank=False)
    assert not e.respond("更像第一张").candidates
    result = e.respond("黑白色的鸟在树上")
    second = result.candidates[1]
    e.load_state(State.from_dict(json.loads(json.dumps(e.state.to_dict()))))
    vote = e.respond("更像第二张")
    assert vote.phase != "identified"
    assert e.state.preference == {second.species.id: .75}
    assert next(c for c in vote.candidates if c.species.id == second.species.id).probability > second.probability
    before = e.state.shown
    e.respond("都不像")
    assert e.state.preference == {k: -.65 for k in before}
    e.respond("撤销图片选择")
    assert not e.state.preference
    e.respond("更像第三张")
    e.respond("看错了，是黄色")
    assert not e.state.preference


def test_pair_and_short_color():
    birds = [b for b in load_species() if b.name_cn in {"灰喜鹊", "喜鹊"}]
    e = Engine(birds, rules, rerank=False, confidence_threshold=1.1)
    e.respond("头部黑色")
    r = e.respond("更像第一张")
    assert r.question_dim == "part:wing"
    e.respond("蓝色")
    assert e.state.observed["part_colors"]["wing"] == "蓝"
    assert compare.difference(e._rank(), e.state) == (None, None)


def test_water_site_and_bill():
    e = Engine(load_species(), rules, rerank=False)
    e.respond("4月浅水边一只白色长腿鸟，嘴黑色")
    e.respond("鸽子那么大")
    r = e.respond("水栖、飞行")
    assert r.candidates[0].species.name_cn == "白鹭"


def test_vote_needs_independent_confirmation():
    birds = [b for b in load_species() if b.name_cn in {"灰喜鹊", "喜鹊"}]
    e = Engine(birds, rules, rerank=False)
    result = e.respond("头部黑色")
    i = e.state.shown.index(next(b.id for b in birds if b.name_cn == "灰喜鹊"))
    assert result.phase == "followup"
    assert e.respond(compare.COMMANDS[i]).phase != "identified"
    assert not e._confirmed_without_photo(e.state.shown[0])
    assert e.respond("翅膀蓝色，尾巴蓝色").phase == "identified"


def test_feedback_api(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from types import SimpleNamespace
    from importlib.util import find_spec, module_from_spec

    # API settings are captured at import. Isolate this app from other CORS/DB tests.
    monkeypatch.setenv("BIRDID_DB", str(tmp_path / "feedback.db"))
    spec = find_spec("birdid.api.main")
    main = module_from_spec(spec)
    spec.loader.exec_module(main)
    monkeypatch.setattr(main, "EXTRACTOR", rules)
    monkeypatch.setattr(main, "RERANKER", SimpleNamespace(available=False))
    client = TestClient(main.app)
    sid = client.post("/session/new").json()["session_id"]

    def chat(message):
        response = client.post("/chat", json={"session_id": sid, "message": message})
        assert response.status_code == 200
        return response.json()

    cards = chat("3月看到黑白色的鸟在树上")["candidates"]
    assert chat("更像第二张")["phase"] != "identified"
    session = main.STORE.get(sid)
    assert session["month"] == 3 and session["preference"] == {cards[1]["id"]: .75}
    assert chat("都不像")["phase"] != "identified"
    assert len(main.STORE.get(sid)["preference"]) == 3
    chat("撤销图片选择")
    assert not main.STORE.get(sid)["preference"]
    chat("更像第一张")
    chat("看错了，是黄色")
    assert not main.STORE.get(sid)["preference"]
