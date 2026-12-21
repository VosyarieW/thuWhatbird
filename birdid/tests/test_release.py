from types import SimpleNamespace

from fastapi.testclient import TestClient

from birdid.api.store import SessionStore
from birdid.dialogue import Engine, State
from birdid.dialogue.state import season_for_month
from birdid.domain import question
from birdid.extraction import rules
from birdid.knowledge import load_species


def test_season_override():
    assert "".join(season_for_month(m) for m in range(1, 13)) == "冬冬春春春夏夏夏秋秋秋冬"
    engine = Engine([], rules, rerank=False)
    engine.respond("7月早晨")
    engine.respond("傍晚")
    assert engine.state.season == "夏"
    engine.respond("冬天")
    assert State.from_dict(engine.state.to_dict()).season == "冬"


def test_correction():
    engine = Engine([], rules, rerank=False)
    engine.respond("嘴黑色，肚子白色，在树上叫")
    engine.state.record_turn("嘴黑色，肚子白色，在树上叫", "")
    engine.respond("刚才看错了，它的肚子不是白色，是黄色")
    obs = engine.state.observed
    assert obs["part_colors"] == {"beak": "黑", "belly": "黄"}
    assert set(obs["colors"]) == {"黄", "黑"}
    assert "白色" not in engine._observation_text("肚子黄")
    engine.respond("没叫")
    assert obs["behavior"] == ["树栖"]
    assert obs["vocalization"] == ["无声"]
    engine.respond("不是黄色")
    assert obs["colors"] == ["黑"]
    engine.respond("不是在树上，而是在水面游泳")
    assert obs["habitat"] == ["水域"]
    assert obs["behavior"] == ["水栖"]


def test_shortlist_question():
    birds = load_species()
    pair = [birds[0].model_copy(deep=True) for _ in range(2)]
    for bird, color in zip(pair, ["红", "蓝"]):
        bird.features.colors = [color]
    ranked = [(bird, 0.5) for bird in pair]
    assert question.choose_dimension(pair, {}, set(), ranked=ranked) == "colors"
    assert "红 / 蓝" in question.build_question("colors", ranked)
    assert question.choose_dimension(pair, {}, {"colors"}, ranked=ranked) is None


def test_store_restart_expiry_and_revision(tmp_path, monkeypatch):
    path = tmp_path / "db"
    clock = [100]
    monkeypatch.setattr("birdid.api.store.time", SimpleNamespace(time=lambda: clock[0]))
    store = SessionStore(path, ttl=10, capacity=2)
    sid = store.create()
    assert store.set(sid, {"turn": 1}, 0)
    assert not store.set(sid, {}, 0)
    assert SessionStore(path).get(sid)["turn"] == 1
    clock[0] += 1
    second = store.create()
    clock[0] += 1
    store.create()
    assert store.get(sid) is None and store.get(second)
    clock[0] += 11
    assert store.get(second) is None


def test_endpoints(tmp_path, monkeypatch):
    monkeypatch.setenv("BIRDID_DB", str(tmp_path / "api.db"))
    monkeypatch.setenv("BIRDID_ORIGINS", "https://birds.example")
    from birdid.api import main
    monkeypatch.setattr(main, "EXTRACTOR", rules)
    monkeypatch.setattr(main, "RERANKER", SimpleNamespace(available=False))
    client = TestClient(main.app)
    assert client.get("/").status_code == 200
    assert client.get("/health").json()["species_count"] == 208
    entries = client.get("/species").json()
    guide = {s["name_cn"]: s["aliases"] for s in entries}
    for name in ("鸳鸯", "沼泽山雀", "大斑啄木鸟"):
        assert next(s for s in entries if s["name_cn"] == name)["commonness"] == "常见"
        assert next(b for b in main.SPECIES if b.name_cn == name).commonness == "偶见"
    assert len(guide) == 208
    assert "小白鹭" in guide["白鹭"]
    assert "红尾斑鸫" in guide["红尾鸫"]
    assert "灰脸鵟鹰" in guide["灰脸𫛭鹰"]
    assert "普通鵟" in guide["普通𫛭"]
    assert client.get("/session/missing").status_code == 404
    assert client.post("/chat", json={"session_id": "missing", "message": "黑"}).status_code == 404
    sid = client.post("/session/new").json()["session_id"]
    for msg in ["冬季白色", "不是白色，是黄色"]:
        assert client.post("/chat", json={"session_id": sid, "message": msg}).json()["candidates"]
    assert client.get("/session/" + sid).json()["turn"] == 2
    assert main.STORE.get(sid)["observed"]["colors"] == ["黄"]
    for origin, status in [("https://birds.example", 200), ("https://other.example", 400)]:
        response = client.options("/chat", headers={
            "Origin": origin, "Access-Control-Request-Method": "POST"})
        assert response.status_code == status
