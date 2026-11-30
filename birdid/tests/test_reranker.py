"""Unit tests for the LLM reranker fusion (pure logic, no LLM)."""
import pytest

from birdid.domain.species import Species, Features
from birdid.dialogue.reranker import fuse, format_observed, species_profile


def make_species(id_, name_cn, **features):
    return Species(
        id=id_, name_cn=name_cn, name_en=name_cn, name_sci=name_cn,
        group="wild", features=Features(**features),
    )


def test_fuse_empty_returns_input():
    sp = [make_species("A", "甲", colors=["黑"])]
    p_det = [(sp[0], 1.0)]
    assert fuse(p_det, {}, lam=0.5) == p_det


def test_fuse_preserves_total_mass():
    sp = [make_species(f"{c}", f"鸟{c}", colors=["黑"]) for c in "ABCDEF"]
    p_det = [(s, 1 / 6) for s in sp]
    rel = {"A": (0.9, "r"), "B": (0.5, "r"), "C": (0.3, "r")}
    fused = fuse(p_det, rel, lam=0.5)
    assert abs(sum(p for _, p in fused) - 1.0) < 1e-9


def test_fuse_boosts_relevant_candidate():
    sp = [make_species("A", "甲", colors=["黑"]), make_species("B", "乙", colors=["黑"])]
    p_det = [(sp[0], 0.5), (sp[1], 0.5)]
    rel = {"A": (0.9, "r"), "B": (0.1, "r")}
    fused = fuse(p_det, rel, lam=0.0)  # fully trust LLM
    assert fused[0][0].id == "A"


def test_fuse_lam_one_is_deterministic():
    sp = [make_species("A", "甲", colors=["黑"]), make_species("B", "乙", colors=["黑"])]
    p_det = [(sp[0], 0.7), (sp[1], 0.3)]
    rel = {"A": (0.1, "r"), "B": (0.9, "r")}
    fused = fuse(p_det, rel, lam=1.0)  # fully trust deterministic
    assert fused[0][0].id == "A"


def test_format_observed():
    obs = {"colors": ["黑", "白"], "size": "中型"}
    text = format_observed(obs)
    assert "黑" in text and "中型" in text


def test_species_profile_includes_marks():
    s = make_species("A", "喜鹊", colors=["黑", "白"], marks=["长尾巴"])
    assert "长尾巴" in species_profile(s)
