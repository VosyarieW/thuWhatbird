"""Reviewed campus context. A place suggests questions, never observed evidence."""
import json
import re
from pathlib import Path

from .domain.ontology import HABITATS

PLACES = json.loads(Path(__file__).with_suffix(".json").read_text(encoding="utf-8"))
INDEX = {}
for row in PLACES:
    if not set(row["habitats"]) <= set(HABITATS):
        raise ValueError(row["id"])
    for name in [row["name"], *row["aliases"]]:
        INDEX.setdefault(name, []).append(row)
# Recognize names without assigning an unreviewed habitat.
INDEX["文北楼"] = []
INDEX["牡丹园"] = []
# Prefer full names such as 新清华学堂 over 清华学堂. Keep shared names ambiguous.
_PATTERN = re.compile("|".join(map(re.escape, sorted(INDEX, key=len, reverse=True))))


def split_location(text):
    names = _PATTERN.findall(text)
    return _PATTERN.sub(" ", text).strip(), names


def ask(names):
    tags = dict.fromkeys(tag for name in names for row in INDEX[name] for tag in row["habitats"])
    options = {"水域": "水面", "树林": "树上", "灌丛": "灌木间", "建筑": "楼体或屋檐",
               "草坪": "草地", "湿地": "浅滩"}
    choices = [options.get(t, t) for t in tags]
    if not choices and not any(INDEX[name] for name in names):
        return f"在{names[-1]}附近，鸟当时具体在哪儿？（树上 / 地面 / 水面 / 建筑上 / 其他地方 / 没看清）"
    if not choices:
        choices = ["人造草面", "跑道", "场边树上"]
    return f"在{names[-1]}附近，鸟当时具体在哪儿？（{' / '.join(choices)} / 其他地方 / 没看清）"
