"""P0 Step 2: generate residency (居留型) from external knowledge via DeepSeek.

Usage:  set DEEPSEEK_API_KEY, then  python scripts/enrich/residency.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "birdid" / "knowledge" / "data"
RECORDS = DATA / "records.json"
RESIDENCY_OUT = DATA / "residency.json"

sys.path.insert(0, str(ROOT))
from birdid.llm import DeepSeekClient

VALID = ["留鸟", "夏候鸟", "冬候鸟", "过境鸟", "迷鸟"]

PROMPT_TMPL = """你是鸟类学专家。请判断以下鸟种在（中国华北/北京地区）的居留类型。

鸟种：{name_cn}（{name_sci}）

只输出一个词，必须是以下之一：留鸟 / 夏候鸟 / 冬候鸟 / 过境鸟 / 迷鸟
不要输出任何其他文字。"""


def main():
    records = json.loads(RECORDS.read_text(encoding="utf-8"))
    existing = {}
    if RESIDENCY_OUT.exists():
        existing = json.loads(RESIDENCY_OUT.read_text(encoding="utf-8"))

    client = DeepSeekClient()
    if not client.available:
        sys.exit("DEEPSEEK_API_KEY not set. export it and re-run.")

    done = 0
    for r in records:
        sci = r["name_sci"]
        if sci in existing and existing[sci]:
            continue
        prompt = PROMPT_TMPL.format(name_cn=r["name_cn"], name_sci=sci)
        try:
            answer = client.chat(prompt, temperature=0.0).strip()
            answer = answer.strip("。. ")
            if answer not in VALID:
                # tolerate e.g. "留鸟（北京为冬候鸟）" by taking first valid token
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
            RESIDENCY_OUT.write_text(
                json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            print(f"progress {done}")

    RESIDENCY_OUT.write_text(
        json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"done: {done} generated, {len(existing)} total in {RESIDENCY_OUT}")


if __name__ == "__main__":
    main()
