"""Local context only. Photo preferences are replaceable, never cumulative."""
import json
import os
from pathlib import Path

MONTHLY = json.loads((Path(__file__).parents[1] / "monthly.json").read_text())
GROUPS = [
    "鸳鸯 绿头鸭 赤麻鸭 绿翅鸭", "黑水鸡 白骨顶", "白鹭 大白鹭 中白鹭 牛背鹭",
    "夜鹭 苍鹭 池鹭", "灰喜鹊 喜鹊 红嘴蓝鹊", "大斑啄木鸟 星头啄木鸟 棕腹啄木鸟",
    "沼泽山雀 大山雀 黄腹山雀 煤山雀 褐头山雀", "珠颈斑鸠 山斑鸠 灰斑鸠 原鸽",
    "白鹡鸰 灰鹡鸰 黄鹡鸰 黄头鹡鸰", "家燕 金腰燕 崖沙燕", "灰椋鸟 丝光椋鸟 八哥 乌鸫",
    "小嘴乌鸦 大嘴乌鸦 秃鼻乌鸦 达乌里寒鸦",
]
PARTS = {"beak": "嘴", "belly": "肚子", "wing": "翅膀", "tail": "尾巴",
         "head": "头部", "back": "背部", "neck": "脖子", "breast": "胸部"}


def difference(ranked, state):
    if len(ranked) < 2 or any(d.startswith("part:") for d in state.asked):
        return None, None
    a, b = [bird for bird, _ in ranked[:2]]
    if not any({a.name_cn, b.name_cn} <= set(group.split()) for group in GROUPS):
        return None, None
    for part, label in PARTS.items():
        if part in state.observed.get("part_colors", {}):
            continue
        x, y = [set(s.features.part_colors.get(part, "")) - {"色"} for s in (a, b)]
        if x and y and x.isdisjoint(y):
            state.pending_part = label
            return "part:" + part, f"区分{a.name_cn}和{b.name_cn}，可以看{label}。它的{label}是什么颜色？（没看清可跳过）"
    return None, None


def adjustments(state):
    weights = {}
    if state.month and os.getenv("BIRDID_MONTHLY") == "1":
        weights = {key: values[state.month - 1] for key, values in MONTHLY.items()}
    for key, delta in state.preference.items():
        weights[key] = weights.get(key, 0) + delta
    return weights


COMMANDS = ("更像第一张", "更像第二张", "更像第三张")


def is_feedback(text):
    return text.strip(" 。！") in (*COMMANDS, "都不像", "撤销图片选择")


def feedback(text, state):
    label = text.strip(" 。！")
    if label == "都不像":
        state.preference = {key: -0.65 for key in state.shown}
    elif label in COMMANDS:
        index = COMMANDS.index(label)
        if index < len(state.shown):
            state.preference = {state.shown[index]: 0.75}
    elif label == "撤销图片选择":
        state.preference = {}
    else:
        return False
    return True
