"""Rule-based feature extraction (offline fallback).

Maps free Chinese text onto the controlled vocabulary without any LLM. Used
when no LLM is configured or when the LLM call fails.
"""
from __future__ import annotations

import re

from ..domain import ontology
from ..campus import split_location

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
    ("比麻雀还小", "微型"), ("麻雀", "小型"), ("很小只", "微型"), ("特别小", "微型"), ("巴掌大", "小型"),
    ("鸽子", "中型"), ("斑鸠", "中型"),
    ("乌鸦", "大型"), ("很大一只", "大型"),
]

_BEHAVIOR_RULES = [
    ("树上", "树栖"), ("树枝", "树栖"), ("树干", "树栖"), ("攀", "攀爬"),
    ("啄木", "攀爬"), ("凿", "攀爬"), ("钻", "攀爬"), ("敲", "攀爬"),
    ("地上", "地栖"), ("地面", "地栖"), ("人造草面", "地栖"), ("跑道", "地栖"), ("草坪", "地栖"),
    ("水里", "水栖"), ("水面", "水栖"), ("游泳", "水栖"), ("潜水", "潜泳"),
    ("飞", "飞行"), ("空中", "飞行"), ("盘旋", "飞行"),
    ("叫", "鸣叫"), ("鸣", "鸣叫"), ("唱", "鸣叫"),
    ("一群", "集群"), ("群", "集群"), ("成群", "集群"),
    ("觅食", "觅食"), ("找吃的", "觅食"), ("啄东西", "觅食"), ("吃", "觅食"),
    ("站", "站立"),
]

_HABITAT_RULES = [
    ("灌木间", "灌丛"), ("树上", "树林"), ("树", "树林"), ("林", "树林"), ("灌丛", "灌丛"), ("灌木", "灌丛"),
    ("草坪", "草坪"), ("草地", "草坪"),
    ("湖", "水域"), ("水", "水域"), ("河", "水域"), ("塘", "水域"), ("溪", "水域"),
    ("湿地", "湿地"), ("浅滩", "湿地"), ("芦苇", "湿地"),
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


def approximate_size(text):
    # Avoid interpreting a tiny bill, eye or patch as a small bird.
    if re.search(r"(?:嘴|头|眼睛?|翅膀|尾巴|斑点|脚|声音|叫声)(?:也|都|看起来)?(?:很小|小小的)", text):
        return False
    return bool(re.search(
        r"(?:^|[，,。；、 ]|体型|个头|身形|鸟|它|看起来|一只)(?:很小|小小的)(?=$|[，,。！；、 ]|一只|的?鸟|在)"
        r"|小鸟(?!大小)", text))


def supplement(text, features):
    """Fill missing fields without replacing model-provided descriptions."""
    features = dict(features or {})
    fallback = extract(text)
    for key in ("size", "colors", "habitat", "behavior"):
        if key in fallback and not features.get(key):
            features[key] = fallback[key]
    if features.get("behavior"):
        features["behavior"] = list(features["behavior"])
    for action in fallback.get("behavior", []):
        if action in ("地栖", "树栖", "水栖", "觅食") and action not in features["behavior"]:
            features["behavior"].append(action)
    if fallback.get("size") == "偏小" and features.get("size") in ("微型", "小型"):
        features["size"] = "偏小"
    return features


def extract(text: str) -> dict:
    """Extract observed features from free text into ontology vocabulary."""
    text, _ = split_location(text)
    text = text.replace("人造草坪", "人工球场").replace("人造草面", "人工球场")
    text = text.replace("不停地", "不停").replace("不断地", "不断")
    observed: dict = {}
    marks = [label for pattern, label in MARKS if re.search(pattern, text)]
    if marks:
        observed["marks"] = marks

    colors = _extract_colors(text.replace("乌鸦", ""))
    if colors:
        observed["colors"] = colors

    parts = part_colors(text)
    if parts:
        observed["part_colors"] = parts

    size = _extract_single(text, _SIZE_RULES) or next((v for v in ontology.SIZES if v in text), None)
    if size:
        observed["size"] = size
    elif approximate_size(text):
        observed["size"] = "偏小"

    behaviors = _extract_multi(text, _BEHAVIOR_RULES)
    for label in ontology.BEHAVIORS:
        if label in text and label not in behaviors:
            behaviors.append(label)
    if behaviors:
        observed["behavior"] = behaviors

    habitats = _extract_multi(text, _HABITAT_RULES)
    for label in ontology.HABITATS:
        if label in text and label not in habitats:
            habitats.append(label)
    if habitats:
        observed["habitat"] = habitats

    time = _extract_single(text, _TIME_RULES)
    if time:
        observed["time"] = time

    if any(k in text for k in ("无声", "不叫", "没声音", "没有叫", "没叫")):
        observed["vocalization"] = ["无声"]
        if "鸣叫" in behaviors:
            behaviors.remove("鸣叫")
            if not behaviors:
                observed.pop("behavior")
    elif "鸣叫" in behaviors:
        observed["vocalization"] = ["有鸣叫"]

    return observed

MARKS = [
    (r"悬停|定点飞行", "悬停"),
    (r"羽冠|冠羽|头[顶上].{0,4}一撮毛", "羽冠"),
    (r"尾[巴羽]?特别长|尾[巴羽]?很长|长的尾羽|长尾", "长尾"),
    (r"翅膀?上?.{0,3}白斑|翼上白斑", "翼上白斑"),
    (r"腹部.{0,2}纵纹", "腹部纵纹"),
    (r"白色?眼圈", "白眼圈"),
    (r"尾巴.{0,4}上下摆动", "上下摆尾"),
]

PARTS = {"肚子": "belly", "腹部": "belly", "嘴巴": "beak", "嘴": "beak",
         "翅膀": "wing", "头部": "head", "尾巴": "tail", "背部": "back",
         "胸部": "breast", "腿": "leg", "脖子": "neck", "颈部": "neck", "喉部": "throat", "头顶": "head"}
_PART = "|".join(PARTS)
_COLOR = "[" + "".join(ontology.COLORS) + "]"


def part_colors(text):
    parts = {**PARTS, "脑袋": "head", "头": "head", "背": "back", "腹": "belly",
             "胸": "breast", "肚皮": "belly", "眼睛": "eye", "眼部": "eye",
             "尾巴末端": "tail", "尾羽": "tail", "胸腹": "breast"}
    pattern = "|".join(sorted(parts, key=len, reverse=True))
    result = {}
    def save(part, color):
        result[parts[part]] = color
        if part == "胸腹":
            result["belly"] = color
    forward = re.sub(f"{_COLOR}{{1,2}}色?的?大?({pattern})", " ", text)
    for match in re.finditer(f"({pattern})(?:和({pattern}))?(?:是|为|呈|的|是个)?({_COLOR}{{1,2}})", forward):
        first, second, color = match.groups()
        save(first, color)
        if second:
            save(second, color)
    for color, part in re.findall(f"({_COLOR}{{1,2}})色?的?大?({pattern})", text):
        save(part, color)
    return result


def replacement_colors(text):
    """Recognize an unambiguous whole-bird color correction, never a body part."""
    match = re.fullmatch(
        rf"(?:我)?(?:刚才|之前)?(?:我)?(?:看错了?|说错了?|更正一下|更正|改成)"
        rf"[，,。！!：: ]*(?:其实|实际上|应该|正确的)?(?:它|整体|颜色)?(?:是|为|改成)?"
        rf"({_COLOR}{{1,2}}色?(?:(?:和|、|与){_COLOR}{{1,2}}色?)?)(?:相间)?的?[。！! ]*",
        text.strip(),
    )
    return _extract_colors(match[1]) if match else None


def correct(text, observed):
    """Remove explicitly rejected values before extracting the positive clause."""
    def replace(match):
        part, old, new = match.groups()
        parts = observed.get("part_colors", {})
        if part:
            parts.pop(PARTS[part], None)
        else:
            for key in list(parts):
                if parts[key] == old:
                    del parts[key]
        if not parts:
            observed.pop("part_colors", None)
        if old not in parts.values() and old in observed.get("colors", []):
            observed["colors"].remove(old)
            if not observed["colors"]:
                del observed["colors"]
        return (part or "") + new if new else ""

    text, count = re.subn(
        rf"({_PART})?不是({_COLOR})色?(?:[，, ]*(?:而是|是|应该是)({_COLOR})色?)?", replace, text)
    def remove_clause(match):
        original, replacement = match.groups()
        for key, values in extract(original).items():
            if key not in observed:
                continue
            if isinstance(values, list):
                observed[key] = [v for v in observed[key] if v not in values]
            elif values == observed[key]:
                observed.pop(key)
            if not observed.get(key):
                observed.pop(key, None)
        return replacement

    text, clauses = re.subn(
        r"不是([^，,。]{1,20}?)(?:[，, ]+是|[，, ]*而是)([^，,。]+)", remove_clause, text)
    return text, bool(count or clauses)
