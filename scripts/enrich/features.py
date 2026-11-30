"""P0 Step 3: generate feature profiles via DeepSeek (batch, cached).

Usage:  set DEEPSEEK_API_KEY, then  python scripts/enrich/features.py
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "birdid" / "knowledge" / "data"
RECORDS = DATA / "records.json"
FEATURES_OUT = DATA / "features.json"

sys.path.insert(0, str(ROOT))
from birdid.llm import DeepSeekClient

PROMPT_TMPL = """你是鸟类学专家。请为以下鸟种生成用于识别的特征档案，只输出 JSON。

鸟种：{name_cn}（{name_sci}）

严格使用以下受控词表取值：
- size 取一个: 微型 / 小型 / 中型 / 大型
- colors 取一个或多个（主色）: 黑 / 白 / 灰 / 褐 / 棕 / 红 / 橙 / 黄 / 绿 / 蓝 / 紫
- behavior 取一个或多个: 树栖 / 地栖 / 水栖 / 飞行 / 觅食 / 鸣叫 / 集群 / 潜泳 / 攀爬 / 站立
- habitat 取一个或多个: 树林 / 灌丛 / 草坪 / 水域 / 湿地 / 建筑 / 农田 / 空中
- diet 取一个或多个: 食虫 / 食谷 / 杂食 / 食鱼 / 食腐 / 食蜜 / 食果

输出 JSON（part_colors 为部位到颜色的映射，可省略）:
{{
  "size": "小型",
  "colors": ["灰", "白"],
  "part_colors": {{"head": "黑", "belly": "白", "wing": "黑白"}},
  "behavior": ["树栖", "鸣叫"],
  "habitat": ["树林", "灌丛"],
  "diet": ["杂食"],
  "voice": "清脆叫声",
  "marks": ["白色眼圈"]
}}

只输出 JSON，不要任何其他文字。"""


def main():
    records = json.loads(RECORDS.read_text(encoding="utf-8"))
    existing = {}
    if FEATURES_OUT.exists():
        existing = json.loads(FEATURES_OUT.read_text(encoding="utf-8"))

    client = DeepSeekClient()
    if not client.available:
        sys.exit("DEEPSEEK_API_KEY not set. export it and re-run.")

    done = 0
    for r in records:
        sci = r["name_sci"]
        if sci in existing and existing[sci].get("features", {}).get("colors"):
            continue
        prompt = PROMPT_TMPL.format(name_cn=r["name_cn"], name_sci=sci)
        try:
            feat = client.chat_json(prompt)
            existing[sci] = {
                "features": feat,
                "confidence": {"features": 0.8},
            }
        except Exception as e:
            print(f"FAIL {sci}: {e}")
            continue
        done += 1
        if done % 20 == 0:
            FEATURES_OUT.write_text(
                json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            print(f"progress {done}, saved checkpoint")
        time.sleep(0.2)

    FEATURES_OUT.write_text(
        json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"done: {done} generated, {len(existing)} total in {FEATURES_OUT}")


if __name__ == "__main__":
    main()
