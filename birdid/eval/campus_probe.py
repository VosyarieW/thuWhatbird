"""Offline paired probes for features triggered by place names alone.

Run python -m birdid.eval.campus_probe. These are constructed examples,
not observations or a list of approved campus habitats.
"""
import json
from pathlib import Path
from argparse import ArgumentParser

from birdid.extraction import rules


PLACES = (
    "清华大学主楼北侧林地", "紫荆学生公寓", "清华大学-文北楼", "牡丹园", "近春园荒岛",
    "紫荆公寓", "紫荆园食堂", "紫操", "绿园", "青桐林广场", "水木清华",
    "主楼", "新清华学堂", "近春园", "清华路", "东操", "听涛园",
)
DESCRIPTIONS = (
    "看到一只鸟",
    "看到一只灰色的鸟停在树上",
    "看到一只黑白相间的鸟在水面游泳",
)


def probe(extract=rules.extract):
    """Compare visual evidence with a neutral place, leaving explicit cues intact."""
    pairs = []
    for description in DESCRIPTIONS:
        control = "在这里附近" + description
        expected = extract(control)
        for place in PLACES:
            text = f"在{place}附近{description}"
            observed = extract(text)
            changes = {}
            for field in ("colors", "part_colors", "habitat", "behavior", "marks", "size"):
                before, after = expected.get(field), observed.get(field)
                if isinstance(before, list) and isinstance(after, list):
                    if set(before) == set(after):
                        continue
                if before != after:
                    changes[field] = {"control": before, "with_place": after}
            pairs.append({"place": place, "control": control, "input": text, "changes": changes})
    return {"count": len(pairs), "changed": sum(bool(p["changes"]) for p in pairs),
            "pairs": pairs}


if __name__ == "__main__":
    parser = ArgumentParser(description="对照加入地名前后的规则提取结果")
    parser.add_argument("--report", type=Path, help="保存全部对照句和差异")
    args = parser.parse_args()
    result = probe()
    print(f"构造对照 {result['count']} 组，加入地名后观察特征改变 {result['changed']} 组")
    for pair in result["pairs"]:
        if pair["changes"]:
            print(pair["input"], json.dumps(pair["changes"], ensure_ascii=False))
    if args.report:
        args.report.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                               encoding="utf-8")
