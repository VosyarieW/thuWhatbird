from types import SimpleNamespace
from birdid.dialogue.evidence import explain, suggestions, chinese
from birdid.domain.species import Features
from birdid.extraction import rules


def test_profile_evidence():
    f = Features(size="小型", colors=["黑"], part_colors={"belly":"黄", "wing":"黑"},
                 behavior=["飞行"])
    rows = explain(f, {"size":"小型", "colors":["黑","白"], "behavior":["觅食"],
                       "part_colors":{"belly":"白", "tail":"白"}})
    states = {row["label"]:row["status"] for row in rows}
    assert states["体型"] == "相符"
    assert states["主色"] == "部分相符"
    assert states["行为"] == states["尾巴颜色"] == "资料不足"
    assert states["腹部颜色"] == "矛盾"
    assert states["翅膀颜色"] == "未观察"


def test_tips_only_use_leading_unobserved_differences():
    birds = []
    for head, wing in [("白","灰"),("灰","灰"),("黑","灰"),("灰","黄")]:
        f = Features(part_colors={"head":head, "wing":wing})
        birds.append(SimpleNamespace(species=SimpleNamespace(features=f)))
    assert suggestions(birds, {}, set()) == ["头部颜色（白 / 灰 / 黑）"]
    assert not suggestions(birds, {"part_colors":{"head":"黑"}}, set())


def test_chinese_labels():
    assert chinese("crown throat belly wing rump eye_stripe supercilium") == (
        "头顶 喉部 腹部 翅膀 腰部 经过眼睛的条纹 眼睛上方的眉纹")
    assert rules.extract("颈部黄色")["part_colors"]["neck"] == "黄"
