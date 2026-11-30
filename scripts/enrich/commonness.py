"""P0: generate campus commonness (校园常见度) via DeepSeek.

The notes field records *notable* sightings (rare/interesting birds), so it
anti-correlates with commonness. A dedicated commonness tier is needed as the
frequency prior.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "birdid" / "knowledge" / "data"
RECORDS = DATA / "records.json"
COMMONNESS_OUT = DATA / "commonness.json"

sys.path.insert(0, str(ROOT))
from birdid.llm import DeepSeekClient

VALID = ["极常见", "常见", "偶见", "罕见"]

PROMPT_TMPL = """你是熟悉中国华北（北京）高校校园鸟类的观鸟专家。请判断以下鸟种在校园环境中的常见程度。

鸟种：{name_cn}（{name_sci}）
（若为家禽/宠物/逃逸引入种，请按其在校园被目击的常见程度判断）

只输出一个词，必须是以下之一：极常见 / 常见 / 偶见 / 罕见
不要输出任何其他文字。"""


def main():
    records = json.loads(RECORDS.read_text(encoding="utf-8"))
    existing = {}
    if COMMONNESS_OUT.exists():
        existing = json.loads(COMMONNESS_OUT.read_text(encoding="utf-8"))

    client = DeepSeekClient()
    if not client.available:
        sys.exit("DEEPSEEK_API_KEY not set.")

    done = 0
    for r in records:
        sci = r["name_sci"]
        if sci in existing and existing[sci]:
            continue
        prompt = PROMPT_TMPL.format(name_cn=r["name_cn"], name_sci=sci)
        try:
            answer = client.chat(prompt, temperature=0.0).strip().strip("。. ")
            if answer not in VALID:
                for v in VALID:
                    if answer.startswith(v):
                        answer = v
                        break
                else:
                    print(f"UNPARSED {sci}: {answer}")
                    continue
            existing[sci] = answer
        except Exception as e:
            print(f"FAIL {sci}: {e}")
            continue
        done += 1
        if done % 50 == 0:
            COMMONNESS_OUT.write_text(
                json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            print(f"progress {done}")

    COMMONNESS_OUT.write_text(
        json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"done: {done} generated, {len(existing)} total")


if __name__ == "__main__":
    main()
