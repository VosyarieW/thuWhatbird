from unittest.mock import Mock

from birdid import campus
from birdid.dialogue import Engine, State
from birdid.dialogue.engine import detail_question
from birdid.domain import bayes
from birdid.eval.campus_probe import probe
from birdid.extraction import rules
from birdid.knowledge import load_species


def test_reviewed_rows():
    rows = {r["id"]: r["habitats"] for r in campus.PLACES}
    assert len(rows) == len(campus.PLACES) == 40
    assert {k for k, v in rows.items() if not v} == {"L07", "L09"}
    assert rows["W09"] == rows["W10"] == ["水域"]
    assert rows["G02"] == ["树林", "建筑"]
    assert rows["G04"] == ["树林"]
    assert rows["B01"] == ["树林", "水域"]
    assert rows["W02"] == ["水域"]
    assert rows["W08"] == ["水域", "灌丛"]


def test_location_only_and_real_evidence():
    extractor = Mock()
    e = Engine(load_species(), extractor, rerank=False)
    r = e.respond("我在工字厅附近看到一只鸟")
    assert not r.candidates and "树上" in r.question and "水面" in r.question
    extractor.extract.assert_not_called()
    e.state.record_turn("工字厅", r.message)
    e.load_state(State.from_dict(e.state.to_dict()))
    e.extractor = rules
    e.respond("树上，灰色")
    assert e.state.observed["habitat"] == ["树林"]
    assert "工字厅" not in e._observation_text("树上")
    assert not State.from_dict({}).places


def test_distinct_places():
    assert probe()["changed"] == 0
    assert campus.split_location("在新清华学堂")[1] == ["新清华学堂"]
    assert "草地" not in campus.ask(["紫操"])
    assert "人造草面" in campus.ask(["西操"])
    assert "水面" in campus.ask(["青桐林"]) and "树上" in campus.ask(["青桐林"])
    assert rules.extract("紫操的人造草坪上") == {}
    assert rules.extract("在地上") == {"behavior": ["地栖"]}
    assert rules.extract("绿园的绿色鸟")["colors"] == ["绿"]


def test_compound_marks_and_parts():
    obs = rules.extract("橙红色胸腹，尾巴红棕色，翅膀有白斑")
    assert obs["part_colors"] == {"breast": "橙红", "belly": "橙红", "tail": "红棕"}
    assert obs["marks"] == ["翼上白斑"]
    assert rules.extract("灰背黄肚子")["part_colors"] == {"back": "灰", "belly": "黄"}
    assert rules.extract("翅膀和尾巴黑色")["part_colors"] == {"tail": "黑", "wing": "黑"}
    assert bayes._part_color_likelihood({"back": "红棕"}, {"back": "棕红"}) == 1


def test_short_part_reply_after_restore():
    birds = load_species()
    e = Engine(birds, rules, rerank=False)
    dim, question = detail_question([(b, 1/3) for b in birds[:3]], e.state)
    assert dim and question
    e.state.mark_asked(dim)
    e.load_state(State.from_dict(e.state.to_dict()))
    e.respond("黄色")
    assert e.state.observed["part_colors"][dim.split(":")[1]] == "黄"
    assert not e.state.pending_part


def test_public_place_phrases():
    for place in ("主楼北侧林地", "紫荆学生公寓", "-文北楼", "牡丹园", "近春园荒岛"):
        extractor = Mock()
        e = Engine(load_species(), extractor, rerank=False)
        result = e.respond(f"我在清华大学{place}看到一只鸟")
        assert result.question and not result.candidates
        extractor.extract.assert_not_called()
    assert campus.split_location("近春园荒岛")[1] == ["近春园荒岛"]
    assert "草地" in campus.ask(["紫荆学生公寓"])
    assert "树上" in campus.ask(["文北楼"])
    assert rules.extract("在紫荆学生公寓看到一只紫色的鸟")["colors"] == ["紫"]


def test_colloquial_size_and_activity():
    for text in ("很小", "小小的", "看到一只小鸟"):
        assert rules.extract(text)["size"] == "偏小"
    assert "size" not in rules.extract("嘴很小")
    assert rules.extract("麻雀那么大")["size"] == "小型"
    assert rules.extract("跟鸽子差不多")["size"] == "中型"
    assert "树栖" in rules.extract("站在树枝上")["behavior"]
    assert "水栖" in rules.extract("在水里游")["behavior"]
    for action in ("找吃的", "啄东西"):
        assert set(rules.extract("在地面上" + action)["behavior"]) == {"地栖", "觅食"}
    assert bayes._size_likelihood("中型", "小型") < bayes._size_likelihood("中型", "偏小") < 1
    e = Engine([], rules, rerank=False)
    e.respond("跟鸽子差不多")
    e.respond("小鸟在树上")
    assert e.state.observed["size"] == "中型"


def test_compound_input_with_partial_model_and_offline():
    partial = Mock()
    partial.extract.return_value = {"colors": ["棕", "褐"], "behavior": ["觅食"]}
    for extractor in (rules, partial):
        e = Engine(load_species(), extractor, rerank=False)
        text = "棕褐色，很小，在地上觅食"
        r = e.respond(text)
        assert e.state.observed["size"] == "偏小"
        assert set(e.state.observed["behavior"]) == {"地栖", "觅食"}
        assert "habitat" not in e.state.observed
        assert r.question_dim == "part:head"
        e.state.record_turn(text, r.message)
        e.load_state(State.from_dict(e.state.to_dict()))
        assert not e.respond("没看清").question


def test_environment_prompt_checks_position_and_candidate_difference():
    from birdid.domain import question
    birds = load_species()
    pair = [birds[0].model_copy(deep=True) for _ in range(2)]
    for bird, env in zip(pair, ["树林", "草坪"]):
        bird.features.habitat = [env]
    e = Engine(pair, rules, rerank=False, confidence_threshold=1)
    r = e.respond("工字厅，在地上找吃的")
    assert r.question_dim == "habitat" and "周围" in r.question
    assert "具体在哪" not in r.question and "出现在哪里" not in r.question
    assert e.respond("没看清").question_dim != "habitat"
    pair[0].features.habitat = ["草坪"]
    assert not question.distinguishes("habitat", [(b, 0.5) for b in pair])
