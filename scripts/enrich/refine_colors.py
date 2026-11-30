"""P0 refine: regenerate 'colors' as dominant (2-3) distinguishing colors.

The first pass listed every color present, which makes the field useless for
discrimination. This pass asks for only the most prominent body colors.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "birdid" / "knowledge" / "data"
RECORDS = DATA / "records.json"
FEATURES = DATA / "features.json"

sys.path.insert(0, str(ROOT))
from birdid.llm import DeepSeekClient

VALID = ["黑", "白", "灰", "褐", "棕", "红", "橙", "黄", "绿", "蓝", "紫"]

PROMPT_TMPL = """你是鸟类学专家。请判断以下鸟种「最显著的体色」——一个普通观察者第一眼会注意到的、覆盖身体最大面积的 2~3 种颜色（主色，忽略眼先、嘴、脚等小范围细节）。

鸟种：{name_cn}（{name_sci}）

只输出一个 JSON 数组，元素必须是以下之一：
黑 / 白 / 灰 / 褐 / 棕 / 红 / 橙 / 黄 / 绿 / 蓝 / 紫
例如：["黑","白"]
只输出 JSON 数组，不要任何其他文字。"""


def main():
    records = json.loads(RECORDS.read_text(encoding="utf-8"))
    features = json.loads(FEATURES.read_text(encoding="utf-8"))

    client = DeepSeekClient()
    if not client.available:
        sys.exit("DEEPSEEK_API_KEY not set.")

    done = 0
    for r in records:
        sci = r["name_sci"]
        prompt = PROMPT_TMPL.format(name_cn=r["name_cn"], name_sci=sci)
        try:
            colors = client.chat_json(prompt, temperature=0.0)
            if isinstance(colors, dict):
                colors = colors.get("colors", [])
            if not isinstance(colors, list):
                print(f"UNPARSED {sci}: {colors}")
                continue
            colors = [c for c in colors if c in VALID]
            if not colors:
                print(f"EMPTY {sci}")
                continue
            features[sci]["features"]["colors"] = colors
        except Exception as e:
            print(f"FAIL {sci}: {e}")
            continue
        done += 1
        if done % 50 == 0:
            FEATURES.write_text(
                json.dumps(features, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            print(f"progress {done}")

    FEATURES.write_text(
        json.dumps(features, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"done: {done} refined")


if __name__ == "__main__":
    main()
