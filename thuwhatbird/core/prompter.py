FOLLOWUP_QUESTIONS = {
    "behavior": {
        "question": "它主要在做什么？是树栖、地上活动、还是在飞？",
        "hint": "比如：在树上叫、在地上觅食、在空中飞",
    },
    "size": {
        "question": "它大概有多大？像麻雀、鸽子、还是乌鸦那么大？",
        "hint": "可以说：麻雀大小、鸽子大小、或者直接描述",
    },
    "location": {
        "question": "它出现在哪里？树上、地上、还是水边？",
        "hint": "比如：树上、地上、湖边、天上",
    },
    "time": {
        "question": "你是什么时候看到的？早上、中午、还是傍晚？",
        "hint": "比如：早上、中午、傍晚、晚上",
    },
    "vocalization": {
        "question": "它叫了吗？是什么声音？",
        "hint": "比如：叫了、清脆的叫声、叽叽喳喳、没说话",
    },
    "colors": {
        "question": "能再具体说说它的颜色吗？除了{known_colors}，还有什么特别的颜色？",
        "hint": "比如：头部是XX色、腹部是XX色、有XX色斑纹",
    },
    "other_features": {
        "question": "它有什么特别的特征吗？比如长尾巴、有冠、眼圈是白色的？",
        "hint": "比如：有红色额头、长尾巴、白色眼圈",
    },
}

RESULT_PROMPT = """识别结果

{top_candidates}

{next_question}
"""

FOLLOWUP_PROMPT = """基于目前的信息，我的推测：

{top_candidates}

{question}
"""

INTRO_PROMPT = """欢迎来到 THUWhatBird！

告诉我你看到了一只什么样的鸟，我帮你认出它来。
你可以描述：颜色、大小、行为，或者任何你注意到的细节。

例如："我看到了一只黑白相间的鸟，在树上叫"
"""


def format_candidates(candidates, emoji=True):
    lines = []
    for i, c in enumerate(candidates, 1):
        bar = "█" * int(c.probability * 20) + "░" * (20 - int(c.probability * 20))
        icon = "[1]" if i == 1 else "[2]" if i == 2 else "[3]"
        reason_str = f"  依据: {'; '.join(c.reasons[:2])}" if c.reasons else ""
        lines.append(f"  {icon} {i}. {c.species.name_cn} — {c.probability:.0%}\n     {bar}{reason_str}")
    return "\n".join(lines)


def format_result(candidates, confidence: str = "high", suggestion: str = "") -> str:
    if confidence == "high":
        top = candidates[0]
        text = f"""确认！这是 **{top.species.name_cn}**（{top.species.name_en}）

置信度: {top.probability:.0%}
原因: {'; '.join(top.reasons[:3])}

"""
    else:
        text = f"""这是我目前最好的推测：

{format_candidates(candidates[:3])}

"""

    if suggestion:
        text += f"\n{suggestion}\n"

    return text


def format_followup(question_data: dict, context: dict = None) -> str:
    question = question_data["question"]
    hint = question_data.get("hint", "")
    if context and "known_colors" in context:
        question = question.replace("{known_colors}", context["known_colors"])
    return f"{question}\n提示: {hint}"


def format_intro() -> str:
    return INTRO_PROMPT