"""Build conservative report-frequency adjustments. Run from repository root."""
import csv
import json
import math
from collections import Counter
from pathlib import Path

from birdid.knowledge import load_species

DATA = Path(__file__).resolve().parents[1]
DOCS = DATA.parent / "docs"


def read(name):
    with (DOCS / name).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def build(end_year=2026):
    counts = {r["观测月"]: int(r["报告份数"] or 0) for r in read("campus-months.csv")
              if int(r["观测月"][:4]) <= end_year}
    months = [[k for k, n in counts.items() if n and int(k[-2:]) == m]
              for m in range(1, 13)]
    birds = load_species()
    rows = read("campus-monthly.csv")
    names = Counter(x["学名"].strip().casefold() for x in rows)
    weights, mapping = {}, []
    for row in rows:
        key = row["学名"].strip().casefold()
        matches = [b for b in birds if b.name_sci.strip().casefold() == key]
        same = [b for b in birds if b.name_cn == row["中文名"]]
        bird = matches[0] if key and len(matches) == names[key] == 1 else None
        if same and bird not in same:
            bird = None
        status = ("学名一致" if bird in same else "学名一致，中文名不同") if bird else (
            "同名异学名，待核" if same else "未唯一匹配")
        mapping.append([row["编号"], row["中文名"], row["学名"], bird.id if bird else "",
                        (bird or same[0]).name_cn if bird or same else "", status])
        if not bird:
            continue
        # Center on this species' overall reporting rate to avoid double counting rarity.
        base = (sum(int(row[k]) for k, n in counts.items() if n) + 1) / (sum(counts.values()) + 20)
        values = []
        for keys in months:
            n = sum(counts[k] for k in keys)
            hits = sum(int(row[k]) for k in keys)
            if not 0 <= hits <= n:
                raise ValueError(row["编号"])
            # Shrink sparse months toward the annual rate with 60 pseudo-reports.
            rate = (hits + 60 * base) / (n + 60)
            values.append(round(max(-0.20, min(0.25, 0.20 * math.log(rate / base))), 6))
        weights[bird.id] = values
    return weights, mapping


if __name__ == "__main__":
    weights, mapping = build()
    (DATA / "monthly.json").write_text(json.dumps(weights, sort_keys=True, indent=1) + "\n")
    with (DOCS / "campus-mapping.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["平台编号", "平台名", "平台学名", "启用ID", "校园名", "匹配情况"])
        writer.writerows(mapping)
    print(Counter(x[-1] for x in mapping))
