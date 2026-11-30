"""Unit tests for the deterministic core (no LLM, no network)."""
import math

import pytest

from birdid.domain import bayes, question
from birdid.domain.species import Species, Features
from birdid.extraction import rules
from birdid.dialogue import Engine


def make_species(id_, name_cn, record_count=1, residency="留鸟", commonness="常见", **features):
    return Species(
        id=id_,
        name_cn=name_cn,
        name_en=name_cn,
        name_sci=name_cn,
        group="wild",
        residency=residency,
        commonness=commonness,
        record_count=record_count,
        features=Features(**features),
    )


# --- Bayes ---

def test_posterior_sums_to_one():
    species = [
        make_species("A", "甲", colors=["黑", "白"], behavior=["树栖"]),
        make_species("B", "乙", colors=["黄"], behavior=["地栖"]),
        make_species("C", "丙", colors=["红"], behavior=["水栖"]),
    ]
    ranked = bayes.posterior(species, {"colors": ["黑", "白"]})
    assert abs(sum(p for _, p in ranked) - 1.0) < 1e-9


def test_color_match_ranks_first():
    black_white = make_species("A", "甲", colors=["黑", "白"])
    yellow = make_species("B", "乙", colors=["黄"])
    ranked = bayes.posterior([black_white, yellow], {"colors": ["黑", "白"]})
    assert ranked[0][0].id == "A"


def test_size_mismatch_penalized_but_not_zero():
    small = make_species("A", "甲", size="小型", colors=["灰"])
    large = make_species("B", "乙", size="大型", colors=["灰"])
    ranked = bayes.posterior([small, large], {"size": "小型"})
    assert ranked[0][0].id == "A"
    assert ranked[1][1] > 0  # mismatch penalized but never zeroed


def test_prior_favors_common_species():
    common = make_species("A", "甲", commonness="极常见", colors=["灰"])
    rare = make_species("B", "乙", commonness="罕见", colors=["灰"])
    ranked = bayes.posterior([common, rare], {})
    assert ranked[0][0].id == "A"


def test_season_factor_filters_migrants():
    summer = make_species("A", "甲", residency="夏候鸟", record_count=5)
    winter = make_species("B", "乙", residency="冬候鸟", record_count=5)
    ranked = bayes.posterior([summer, winter], {}, season="夏")
    assert ranked[0][0].id == "A"


# --- Question selection ---

def test_choose_dimension_returns_unasked():
    species = [
        make_species("A", "甲", colors=["黑"]),
        make_species("B", "乙", colors=["白"]),
    ]
    dim = question.choose_dimension(species, {"size": "小型"}, asked=set())
    assert dim is not None
    assert dim != "size"


def test_choose_dimension_none_when_all_asked():
    species = [make_species("A", "甲", colors=["黑"])]
    observed = {d: None for d in []}
    asked = {"size", "colors", "behavior", "habitat", "time", "vocalization"}
    dim = question.choose_dimension(species, observed, asked)
    assert dim is None


# --- Rule extraction ---

def test_extract_colors_and_behavior():
    obs = rules.extract("看到一只黑白相间的鸟在树上叫")
    assert "黑" in obs["colors"]
    assert "白" in obs["colors"]
    assert "树栖" in obs["behavior"]
    assert "鸣叫" in obs["behavior"]


def test_extract_size():
    obs = rules.extract("有麻雀那么大的鸟")
    assert obs["size"] == "小型"


def test_extract_empty():
    assert rules.extract("就一只鸟") == {}


# --- Engine ---

def test_engine_result_on_strong_match():
    species = [
        make_species("A", "喜鹊", record_count=10, colors=["黑", "白"], behavior=["树栖", "地栖"]),
        make_species("B", "黄鹂", record_count=2, colors=["黄"]),
    ]
    eng = Engine(species, extractor=rules, confidence_threshold=0.7, rerank=False)
    resp = eng.respond("黑白相间的鸟在树上")
    assert resp.phase in ("result", "followup")
    assert resp.candidates[0].species.name_cn == "喜鹊"


def test_engine_asks_followup_on_vague():
    species = [
        make_species("A", "甲", colors=["黑"]),
        make_species("B", "乙", colors=["白"]),
        make_species("C", "丙", colors=["灰"]),
    ]
    eng = Engine(species, extractor=rules, confidence_threshold=0.99, rerank=False)
    resp = eng.respond("一只鸟")
    assert resp.phase == "followup"
    assert resp.question is not None
