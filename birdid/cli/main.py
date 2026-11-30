"""Command-line interface for THUWhatBird."""
from __future__ import annotations

import sys

from ..dialogue import Engine
from ..extraction import rules
from ..extraction.llm_extractor import LLMExtractor
from ..knowledge import load_species

BAR_WIDTH = 20


def _bar(prob: float) -> str:
    filled = int(round(prob * BAR_WIDTH))
    return "█" * filled + "░" * (BAR_WIDTH - filled)


def _render_candidates(candidates, show_reasons: bool = True) -> str:
    lines = []
    for i, c in enumerate(candidates, 1):
        lines.append(f"  {i}. {c.species.name_cn}  {c.probability:.0%}")
        lines.append(f"     {_bar(c.probability)}")
        if show_reasons and c.reasons:
            lines.append(f"     依据: {'；'.join(c.reasons[:3])}")
    return "\n".join(lines)


def _intro() -> str:
    return (
        "THUWhatBird - 清华校园鸟类识别助手\n"
        "告诉我你看到的鸟是什么样子（颜色、大小、行为、地点、时间），"
        "我会给出推测和概率，并继续追问以缩小范围。\n"
        "输入 quit / 退出 结束。\n"
        '示例：我看到一只黑白相间的鸟，在树上叫'
    )


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    species = load_species()
    llm = LLMExtractor()
    extractor = llm if llm.available else rules
    engine = Engine(species, extractor=extractor)

    print(_intro())
    if llm.available:
        print("[已启用 DeepSeek 智能特征识别]")

    while True:
        try:
            text = input("\n你 >> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if text.lower() in ("quit", "exit", "q", "退出"):
            print("再见！")
            break
        if not text:
            continue

        resp = engine.respond(text)
        engine.state.record_turn(text, "")

        if resp.phase == "unknown":
            print("\n根据当前描述没找到匹配的鸟。请补充颜色、体型或行为等细节。")
            continue

        if resp.phase == "result":
            print("\n【识别结果】")
        else:
            print("\n【初步推测】")
        print(_render_candidates(resp.candidates))

        if resp.phase == "result":
            top = resp.candidates[0]
            if top.species.protected:
                print(f"\n注意：{top.species.name_cn} 属国家 {top.species.nfga} 级保护动物。")
            if top.species.iucn in ("VU", "EN", "CR", "NT"):
                print(f"IUCN 等级：{top.species.iucn}")
            print("\n如果还不确定，可以继续补充更多特征。")
        else:
            print(f"\n[追问] {resp.question}")


if __name__ == "__main__":
    main()
