import pytest
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from thuwhatbird.core import KnowledgeBase, Reasoner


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
