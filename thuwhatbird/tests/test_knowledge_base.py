import pytest
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from thuwhatbird.core import KnowledgeBase, Reasoner


def test_load_birds():
    kb = KnowledgeBase("data/birds.json")
    assert len(kb.species) > 0
    assert len(kb.species) == 31


def test_get_by_id():
    kb = KnowledgeBase("data/birds.json")
    sp = kb.get_by_id("MAZQE")
    assert sp is not None
    assert sp.name_cn == "麻雀"


def test_filter_by_color():
    kb = KnowledgeBase("data/birds.json")
    results = kb.filter({"colors": ["黑色", "白色"]})
    assert len(results) > 0
    names = [r.name_cn for r in results]
    assert "喜鹊" in names or "灰喜鹊" in names


def test_reasoner_ranks():
    kb = KnowledgeBase("data/birds.json")
    reasoner = Reasoner(kb)
    candidates = reasoner.calculate_probabilities({"colors": ["白色", "黑色"], "behavior": ["树栖"]})
    assert len(candidates) > 0
    assert candidates[0].probability > 0
    assert candidates[0].probability >= candidates[-1].probability


def test_reasoner_scoring():
    kb = KnowledgeBase("data/birds.json")
    reasoner = Reasoner(kb)
    candidates = reasoner.calculate_probabilities({"colors": ["白色", "黑色"], "size": "中型"})
    for c in candidates:
        assert 0 <= c.probability <= 1
