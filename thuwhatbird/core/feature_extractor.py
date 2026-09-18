import json
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class ExtractedFeatures:
    size: Optional[str] = None
    colors: list[str] = field(default_factory=list)
    distinctive_marks: list[str] = field(default_factory=list)
    behavior: list[str] = field(default_factory=list)
    location: Optional[str] = None
    time: Optional[str] = None
    vocalization: Optional[str] = None
    other_features: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        result = {}
        if self.size:
            result["size"] = self.size
        if self.colors:
            result["colors"] = self.colors
        if self.distinctive_marks:
            result["distinctive_marks"] = self.distinctive_marks
        if self.behavior:
            result["behavior"] = self.behavior
        if self.location:
            result["location"] = self.location
        if self.time:
            result["time"] = self.time
        if self.vocalization:
            result["vocalization"] = self.vocalization
        if self.other_features:
            result["other_features"] = self.other_features
        return result

    def has_any(self) -> bool:
        return bool(self.size or self.colors or self.behavior or
                    self.location or self.time or self.vocalization or
                    self.other_features)


_FEATURE_EXTRACTION_PROMPT = """你是一个鸟类观察专家。请从用户的自然语言描述中提取以下结构化信息：

用户描述：{user_input}

请提取：
1. 颜色（primary_color, secondary_color, distinctive_marks）
2. 体型（size: 小型/中型/大型/未知）
3. 行为（behavior: 树栖/地栖/水栖/飞行/站立/觅食）
4. 地点（location: 树上/地上/水面/空中/校园哪个区域）
5. 时间（time: 早晨/中午/傍晚/夜间/未知）
6. 叫声（vocalization: 有/无/描述）
7. 其他特征（other_distinctive_features）

输出JSON格式，只输出确定的信息，不确定的字段设为null。

严格只输出JSON，不要其他文字。"""


class FeatureExtractor:
    def __init__(self, llm_client=None):
        self.llm_client = llm_client

    def extract(self, user_input: str) -> ExtractedFeatures:
        if self.llm_client:
            return self._extract_with_llm(user_input)
        return self._extract_with_rules(user_input)

    def _extract_with_llm(self, user_input: str) -> ExtractedFeatures:
        prompt = _FEATURE_EXTRACTION_PROMPT.format(user_input=user_input)
        try:
            response = self.llm_client.chat(prompt)
            features = json.loads(response)
            return self._dict_to_features(features)
        except Exception:
            return self._extract_with_rules(user_input)

    def _extract_with_rules(self, user_input: str) -> ExtractedFeatures:
        features = ExtractedFeatures()
        text = user_input.lower()

        color_map = {
            "黑": "黑色", "白": "白色", "灰": "灰色", "褐": "褐色",
            "棕": "棕色", "绿": "绿色", "蓝": "蓝色", "黄": "黄色",
            "红": "红色", "花": "花色",
        }
        for keyword, color in color_map.items():
            if keyword in text and color not in features.colors:
                features.colors.append(color)

        size_map = [
            ("麻雀", "小型"), ("鸽子", "中型"), ("乌鸦", "大型"),
            ("很小", "微型"), ("巴掌大", "小型"),
        ]
        for kw, sz in size_map:
            if kw in text:
                features.size = sz
                break

        behavior_map = [
            ("树上", "树栖"), ("树枝", "树栖"), ("叫", "鸣叫"),
            ("地上", "地栖"), ("水里", "水栖"), ("飞", "飞行"),
            ("站立", "站立"), ("觅食", "觅食"),
        ]
        for kw, beh in behavior_map:
            if kw in text and beh not in features.behavior:
                features.behavior.append(beh)

        location_map = [
            ("树上", "树上"), ("地上", "地上"), ("水面", "水面"),
            ("空中", "空中"), ("湖边", "湖边"), ("草坪", "草坪"),
        ]
        for kw, loc in location_map:
            if kw in text and not features.location:
                features.location = loc

        time_map = [
            ("早晨", "早晨"), ("早上", "早晨"), ("中午", "中午"),
            ("傍晚", "傍晚"), ("晚上", "夜间"), ("夜间", "夜间"),
        ]
        for kw, t in time_map:
            if kw in text and not features.time:
                features.time = t

        if "叫" in text or "鸣" in text:
            features.vocalization = "有鸣叫"

        return features

    def _dict_to_features(self, d: dict) -> ExtractedFeatures:
        return ExtractedFeatures(
            size=d.get("size"),
            colors=d.get("colors", []) or [],
            distinctive_marks=d.get("distinctive_marks", []) or [],
            behavior=d.get("behavior", []) or [],
            location=d.get("location"),
            time=d.get("time"),
            vocalization=d.get("vocalization"),
            other_features=d.get("other_features", []) or [],
        )
