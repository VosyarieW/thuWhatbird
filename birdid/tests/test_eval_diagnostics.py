"""Development tooling must not change recognition or historical report semantics."""
import json
from types import SimpleNamespace

import pytest

from birdid.eval.campus_probe import DESCRIPTIONS, PLACES, probe
from birdid.eval.diagnostics import diagnose, rank_group
from birdid.eval.evaluate import main, play
from birdid.dialogue import State


def test_opt_in_preserves_metrics(tmp_path):
    path = tmp_path / "diagnostic.json"
    normal = main(offline=True, report=path)
    original = json.loads(path.read_text(encoding="utf-8"))
    detailed = main(offline=True, report=path, diagnostics=True)
    doc = json.loads(path.read_text(encoding="utf-8"))
    assert detailed == doc["summary"]
    groups = detailed.pop("diagnostics")
    assert normal == detailed
    assert [groups[k]["count"] for k in ("all", "original", "extension")] == [60, 30, 30]
    for group in groups.values():
        assert sum(group["final_ranks"].values()) == sum(group["stop_reasons"].values()) == group["count"]
    for case, old in zip(doc["cases"], original["cases"], strict=True):
        assert case["turns"][0]["input"] == old["desc"]
        for t, prior in zip(case["turns"], old["turns"], strict=True):
            assert {key: t[key] for key in prior} == prior
            assert t["recall15"] == (case["expected_id"] in t["shortlist"])
            assert len(t["candidates"]) <= 5
            assert "observed" in t and "observed" not in prior


def test_snapshot_survives_correction():
    state = State()
    target = SimpleNamespace(id="A", features=SimpleNamespace(size="小型"))

    def respond(text):
        state.update({"part_colors": {"wing": "白" if state.turn == 0 else "灰"}})
        return SimpleNamespace(message="", candidates=[], shortlist=(), confidence=0,
                               phase="followup" if state.turn == 0 else "unknown",
                               reason="", question=None, question_dim="size")

    engine = SimpleNamespace(state=state, max_turns=2, respond=respond, reset=lambda: None)
    trace = play(engine, {"desc": "翅膀白"}, target, "冬", diagnostics=True)["turns"]
    assert [t["observed"]["part_colors"]["wing"] for t in trace] == ["白", "灰"]
    assert all(t["season"] == "冬" for t in trace)


def test_separate_wrong_decision_and_rank_miss():
    turn = dict(candidates=[{"name": "麻雀"}], phase="identified", score=0.73,
                reason="threshold", rank=3, recall15=True, question_dim=None)
    report = diagnose([dict(expected="北红尾鸲", desc="翼斑", turns=[turn])])
    assert "extension" not in report
    assert report["all"]["wrong_identifications"][0]["predicted"] == "麻雀"
    assert report["all"]["final_ranks"] == {"rank_2_3": 1}
    assert rank_group(dict(turn, rank=None)) == "shortlisted_not_shown"
    assert rank_group(dict(turn, rank=None, recall15=False)) == "missed_shortlist"
    assert rank_group(dict(turn, rank=None, candidates=[])) == "no_candidates_shown"
    with pytest.raises(ValueError):
        diagnose([dict(turns=[dict(turn, phase="followup")])])


def test_diagnostics_reject_incomplete_runs(tmp_path):
    with pytest.raises(ValueError):
        main(offline=True, diagnostics=True)
    with pytest.raises(ValueError):
        main(offline=True, report=tmp_path / "x", diagnostics=True, mode="first_hit")


def test_probe_separates_name_and_observation():
    def mock_extract(text):
        return {"colors": ["灰", "紫"] if "紫荆公寓" in text else ["灰"]}

    report = probe(mock_extract)
    assert report["count"] == len(PLACES) * len(DESCRIPTIONS)
    assert report["changed"] == len(DESCRIPTIONS)
    for pair in report["pairs"]:
        if pair["changes"]:
            assert pair["changes"]["colors"] == {"control": ["灰"], "with_place": ["灰", "紫"]}
            assert pair["place"] == "紫荆公寓"
    assert probe(lambda text: {})["changed"] == 0


def test_real_rules_keep_explicit_cues_and_do_not_add_new_place_errors():
    # Known v0.4 differences may disappear. New fields or places need review.
    known = {
        "紫荆公寓": {"colors"}, "紫荆园食堂": {"colors"}, "紫操": {"colors"},
        "绿园": {"colors"}, "青桐林广场": {"colors", "habitat"},
        "水木清华": {"habitat"}, "主楼": {"habitat"},
    }
    from birdid.extraction import rules

    for pair in probe()["pairs"]:
        assert pair["changes"].keys() <= known.get(pair["place"], set()), pair
        actual = rules.extract(pair["input"])
        if "灰色" in pair["input"]:
            assert "灰" in actual["colors"] and "树栖" in actual["behavior"]
        if "游泳" in pair["input"]:
            assert {"黑", "白"} <= set(actual["colors"])
            assert "水域" in actual["habitat"] and "水栖" in actual["behavior"]
