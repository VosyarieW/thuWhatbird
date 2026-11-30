"""Rule-based feature extraction (offline fallback).

Maps free Chinese text onto the controlled vocabulary without any LLM. Used
when no LLM is configured or when the LLM call fails.
"""
from __future__ import annotations

from ..domain import ontology

_COLOR_MORPHEMES = {
    "黑": "黑", "乌": "黑", "墨": "黑",
    "白": "白", "雪": "白", "银": "灰",
    "灰": "灰", "蓝灰": "灰",
    "褐": "褐", "茶": "褐",
    "棕": "棕", "栗": "棕", "锈": "棕",
    "红": "红", "朱": "红", "赤": "红",
    "橙": "橙",
    "黄": "黄", "金": "黄",
    "绿": "绿", "翠": "绿", "青": "绿",
    "蓝": "蓝", "青蓝": "蓝",
    "紫": "紫",
}

_SIZE_RULES = [
    ("麻雀", "小型"), ("很小只", "微型"), ("特别小", "微型"), ("巴掌大", "小型"),
    ("鸽子", "中型"), ("斑鸠", "中型"),
    ("乌鸦", "大型"), ("很大一只", "大型"),
]

_BEHAVIOR_RULES = [
    ("树上", "树栖"), ("树枝", "树栖"), ("树干", "树栖"), ("攀", "攀爬"),
    ("啄木", "攀爬"), ("凿", "攀爬"), ("钻", "攀爬"), ("敲", "攀爬"),
    ("地上", "地栖"), ("地面", "地栖"), ("草坪", "地栖"),
    ("水里", "水栖"), ("水面", "水栖"), ("游泳", "水栖"), ("潜水", "潜泳"),
    ("飞", "飞行"), ("空中", "飞行"), ("盘旋", "飞行"),
    ("叫", "鸣叫"), ("鸣", "鸣叫"), ("唱", "鸣叫"),
    ("一群", "集群"), ("群", "集群"), ("成群", "集群"),
    ("觅食", "觅食"), ("吃", "觅食"),
    ("站", "站立"),
]

_HABITAT_RULES = [
    ("树上", "树林"), ("树", "树林"), ("林", "树林"), ("灌丛", "灌丛"), ("灌木", "灌丛"),
    ("草坪", "草坪"), ("草地", "草坪"), ("地上", "草坪"),
    ("湖", "水域"), ("水", "水域"), ("河", "水域"), ("塘", "水域"), ("溪", "水域"),
    ("湿地", "湿地"), ("芦苇", "湿地"),
    ("楼", "建筑"), ("屋顶", "建筑"), ("建筑", "建筑"), ("屋檐", "建筑"),
    ("空中", "空中"), ("天上", "空中"), ("飞", "空中"),
]

_TIME_RULES = [
    ("早晨", "早晨"), ("早上", "早晨"), ("清晨", "早晨"), ("上午", "早晨"),
    ("中午", "中午"), ("正午", "中午"),
    ("傍晚", "傍晚"), ("黄昏", "傍晚"), ("下午", "傍晚"),
    ("晚上", "夜间"), ("夜里", "夜间"), ("夜间", "夜间"), ("晚上", "夜间"),
]


def _extract_colors(text: str) -> list[str]:
    found = []
    for morph, color in _COLOR_MORPHEMES.items():
        if morph in text and color not in found:
            found.append(color)
    return found


def _extract_single(text: str, rules) -> str | None:
    for kw, val in rules:
        if kw in text:
            return val
    return None


def _extract_multi(text: str, rules) -> list[str]:
    found = []
    for kw, val in rules:
        if kw in text and val not in found:
            found.append(val)
    return found


def extract(text: str) -> dict:
    """Extract observed features from free text into ontology vocabulary."""
    observed: dict = {}

    colors = _extract_colors(text)
    if colors:
        observed["colors"] = colors

    size = _extract_single(text, _SIZE_RULES)
    if size:
        observed["size"] = size

    behaviors = _extract_multi(text, _BEHAVIOR_RULES)
    if behaviors:
        observed["behavior"] = behaviors

    habitats = _extract_multi(text, _HABITAT_RULES)
    if habitats:
        observed["habitat"] = habitats

    time = _extract_single(text, _TIME_RULES)
    if time:
        observed["time"] = time

    if "叫" in text or "鸣" in text or "唱" in text:
        observed["vocalization"] = ["有鸣叫"]
    elif any(k in text for k in ("无声", "不叫", "没声音")):
        observed["vocalization"] = ["无声"]

    return observed
