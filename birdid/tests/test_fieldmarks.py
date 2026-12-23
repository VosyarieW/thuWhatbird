import pytest

from birdid.dialogue import Engine, State
from birdid.domain import fieldmarks
from birdid.knowledge import load_species
from birdid.extraction import rules

BIRDS = load_species()


def engine():
    e = Engine(BIRDS, rules, rerank=False)
    e.state.set_season(None)
    return e


def test_names():
    names = {b.name_cn for b in BIRDS}
    for cue in fieldmarks.CUES.values():
        assert set(cue.birds.split()) <= names


@pytest.mark.parametrize('text,expected', [
    ('水面上褐头的鸭子，中央尾羽像针一样长', '针尾鸭'),
    ('头顶有扇形羽冠', '戴胜'),
    ('红嘴，蓝色大长尾巴', '红嘴蓝鹊'),
    ('水里一只小鸭，栗色脑袋，绿色眼罩', '绿翅鸭'),
    ('针一样的尾巴', '针尾鸭'),
    ('脖子旁有黑底白点', '珠颈斑鸠'),
    ('头上的毛像一把展开的扇子，嘴细长向下弯', '戴胜'),
])
def test_leader(text, expected):
    result = engine().respond(text)
    assert result.candidates[0].species.name_cn == expected
    assert '关键特征' in result.candidates[0].reasons[0]


@pytest.mark.parametrize('text', [
    '没看清有没有绿色眼罩', '没有扇形羽冠', '不确定是否有扇形羽冠',
    '扇形羽冠，绿色眼罩', '扇形羽冠，黑白色，在水里游泳', '尾巴分叉',
    '白眼圈', '黑白色的鸟', '没有尾下红斑', '只有扇形羽冠',
])
def test_withhold(text):
    assert engine().respond(text).phase != 'identified'


def test_negative_unknown_and_restore():
    e = engine()
    e.respond('没看清扇形羽冠')
    assert not e.state.observed
    e.respond('扇形羽冠')
    e.respond('没有扇形羽冠')
    assert '扇形羽冠' in e.state.observed['denied']
    assert 'cues' not in e.state.observed
    e.respond('确实有扇形羽冠')
    assert 'denied' not in e.state.observed
    e.respond('更正，头部黑色')
    assert 'cues' not in e.state.observed


def test_woodpecker_session():
    e = engine()
    first = e.respond('在树干上凿木头，黑白相间')
    assert first.question_dim == 'part:undertail'
    e.state.record_turn('在树干上凿木头，黑白相间', first.message)
    e.load_state(State.from_dict(e.state.to_dict()))
    result = e.respond('鲜红')
    assert result.candidates[0].species.name_cn == '大斑啄木鸟'
    assert result.phase == 'identified'
    e.respond('更正，尾下不是红色，是白色')
    assert '尾下红斑' not in e.state.observed.get('cues', [])


def test_water_and_ambiguous_words():
    assert '地栖' not in rules.extract('在树干上不停地凿木头')['behavior']
    assert engine().respond('在荷塘里游泳，嘴红色').question_dim != 'habitat'


def test_cues_do_not_stack():
    e = engine()
    e.respond('有扇形羽冠')
    e.respond('扇形羽冠')
    assert e.state.observed['cues'] == ['扇形羽冠']
