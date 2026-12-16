"""LLM-based feature extraction (DeepSeek) with rule fallback."""
from __future__ import annotations

from ..domain import ontology
from ..llm import DeepSeekClient
from ..llm.resilience import Circuit
from . import rules

PROMPT = """你是观鸟专家，从用户对一只鸟的描述中提取结构化特征用于识别。只输出 JSON。

用户描述：{text}

规则：
- size 取一个或 null: 微型 / 小型 / 中型 / 大型
- colors 是身体最主要的颜色（1~3 个），取值: 黑/白/灰/褐/棕/红/橙/黄/绿/蓝/紫
- part_colors 是"某个具体部位的颜色"（对象），部位仅限: head/neck/back/belly/wing/tail/beak/throat/breast/leg/eye
  例如用户说"嘴是黄的" -> {{"beak": "黄"}}；"头顶白色" -> {{"head": "白"}}；"脖子有黑斑" -> {{"neck": "黑"}}
- behavior 取一个或多个: 树栖/地栖/水栖/飞行/觅食/鸣叫/集群/潜泳/攀爬/站立
  （注意：啄木、凿木头、在树干上凿洞、攀在树干上 = 攀爬）
- habitat 取一个或多个: 树林/灌丛/草坪/水域/湿地/建筑/农田/空中
- time 取一个或 null: 早晨/中午/傍晚/夜间
- marks 是"用户提到的、区别于其他鸟的特征短语"数组（可为空），每条要简短（2~6 字），
  例如"长尾巴"、"脖子黑斑"、"头顶羽冠"、"黄脚"，不要整句照抄

不确定的字段填 null 或空数组。只输出 JSON，不要其他文字。

示例：
用户描述：看到一只黑白相间、尾巴很长的鸟，叫声很大
{{"size": null, "colors": ["黑","白"], "part_colors": {{}}, "behavior": ["鸣叫"], "habitat": [], "time": null, "marks": ["长尾巴"]}}

用户描述：嘴是黄色的黑鸟，在地上找吃的
{{"size": null, "colors": ["黑"], "part_colors": {{"beak": "黄"}}, "behavior": ["地栖","觅食"], "habitat": [], "time": null, "marks": []}}

用户描述：在树干上不停啄木头
{{"size": null, "colors": [], "part_colors": {{}}, "behavior": ["攀爬","树栖"], "habitat": ["树林"], "time": null, "marks": ["啄木"]}}"""


class LLMExtractor:
    def __init__(self, client: DeepSeekClient | None = None):
        self.client = client or DeepSeekClient()
        self.circuit = Circuit("extract")

    @property
    def available(self) -> bool:
        return self.client.available

    def extract(self, text: str) -> dict:
        if not self.available:
            return rules.extract(text)

        def run():
            data = self.client.chat_json(PROMPT.format(text=text), temperature=0.0)
            if not isinstance(data, dict) or not data.keys() & {
                "size", "colors", "part_colors", "behavior", "habitat", "time", "marks"
            }:
                raise ValueError("Missing feature fields")
            return self._normalize(data)

        return self.circuit.call(run, lambda: rules.extract(text))

    def _normalize(self, data: dict) -> dict:
        observed: dict = {}
        if not isinstance(data, dict):
            return observed

        size = data.get("size")
        if size and ontology.is_valid_size(size):
            observed["size"] = size

        colors = [c for c in data.get("colors") or [] if ontology.is_valid_color(c)]
        if colors:
            observed["colors"] = colors

        pc = data.get("part_colors") or {}
        norm_pc = {}
        for part, color in pc.items():
            canon = ontology.PART_ALIASES.get(part, part)
            if canon in ontology.CANONICAL_PARTS and color:
                norm_pc[canon] = str(color)
        if norm_pc:
            observed["part_colors"] = norm_pc

        behavior = [b for b in data.get("behavior") or [] if ontology.is_valid_behavior(b)]
        if behavior:
            observed["behavior"] = behavior

        habitat = [h for h in data.get("habitat") or [] if ontology.is_valid_habitat(h)]
        if habitat:
            observed["habitat"] = habitat

        time = data.get("time")
        if time in ontology.TIMES_OF_DAY:
            observed["time"] = time

        marks = [str(m).strip() for m in (data.get("marks") or []) if str(m).strip()]
        if marks:
            observed["marks"] = marks

        return observed
