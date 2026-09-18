import sys
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt

sys.stdout.reconfigure(encoding="utf-8")

from thuwhatbird.core import (
    KnowledgeBase, FeatureExtractor, Reasoner, ConversationState,
    format_candidates, format_result, format_followup, format_intro,
)
from thuwhatbird.config import AppConfig
from thuwhatbird.core.prompter import FOLLOWUP_QUESTIONS


def main():
    config = AppConfig()
    console = Console(emoji=False)

    kb = KnowledgeBase(config.data.birds_file)
    extractor = FeatureExtractor()
    reasoner = Reasoner(kb)
    state = ConversationState()

    console.print(Panel(format_intro(), title="THUWhatBird", expand=False))

    while True:
        user_input = Prompt.ask("\n[bold cyan]你说[/bold cyan]", default="退出")
        if user_input == "退出" or user_input.lower() in ("quit", "exit", "q"):
            console.print("\n[dim]再见！下次再帮你认鸟~[/dim]")
            break

        features = extractor.extract(user_input).to_dict()
        state.update(features)
        state.add_turn(user_input, "")

        for key, value in features.items():
            if value and value != []:
                state.mark_asked(key)

        candidates = reasoner.rank_candidates(state.features, top_n=config.recognition.max_candidates)
        state.candidates = candidates

        confidence = candidates[0].probability if candidates else 0.0

        if confidence >= config.recognition.confidence_threshold and candidates:
            state.phase = "RESULT"
            console.print(format_result(candidates[:3], confidence="high"))
        elif candidates:
            state.phase = "IDENTIFYING"
            console.print(format_result(candidates[:3], confidence="low"))
        else:
            console.print("\n[yellow]根据当前描述没找到匹配的鸟。试试提供更多细节？比如颜色、体型或行为。[/yellow]")
            continue

        if state.progress() < 1.0 and state.turn_count < config.recognition.max_turns:
            question = pick_next_question(state)
            if question:
                state.mark_asked(question.get("feature", ""))
                console.print(Panel(
                    format_followup(question, {"known_colors": ", ".join(state.features.get("colors", []))}),
                    title="追问", expand=False
                ))


def pick_next_question(state: ConversationState) -> dict:
    missing = state.missing_features()
    if not missing:
        return None

    priority_order = ["behavior", "vocalization", "location", "time", "size", "colors", "other_features"]
    for feat in priority_order:
        if feat in missing:
            q = FOLLOWUP_QUESTIONS.get(feat, {"question": "还有什么你想补充的吗？"})
            return {"feature": feat, "question": q["question"], "hint": q.get("hint", "")}

    return None