import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from thuwhatbird.core import ConversationState, FeatureExtractor, ExtractedFeatures


def test_extracted_features():
    features = ExtractedFeatures(colors=["黑色", "白色"], behavior=["树栖"])
    d = features.to_dict()
    assert "colors" in d
    assert d["colors"] == ["黑色", "白色"]
    assert "behavior" in d


def test_conversation_state():
    state = ConversationState()
    state.update({"colors": ["黑色"], "behavior": ["树栖"]})
    assert state.features["colors"] == ["黑色"]
    assert state.features["behavior"] == ["树栖"]
    assert state.progress() > 0


def test_conversation_missing_features():
    state = ConversationState()
    state.update({"colors": ["黑色"]})
    missing = state.missing_features()
    assert "size" in missing
    assert "behavior" in missing
    assert "location" in missing
    assert "time" in missing


def test_feature_extractor_rules():
    extractor = FeatureExtractor()
    features = extractor.extract("我看到了一只黑白相间的鸟在树上叫")
    assert "黑色" in features.colors or "白色" in features.colors
    assert "树栖" in features.behavior
    assert features.vocalization == "有鸣叫"