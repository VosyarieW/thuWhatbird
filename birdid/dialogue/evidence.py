"""Explain ranked profiles without changing their scores."""
import re
from itertools import combinations
from ..domain import fieldmarks
from ..domain.ontology import PART_ALIASES

PARTS = dict(head="头部", belly="腹部", back="背部", wing="翅膀", tail="尾巴",
             breast="胸部", neck="颈部", beak="嘴", throat="喉部", leg="腿", eye="眼睛",
             crown="头顶", rump="腰部", eye_stripe="经过眼睛的条纹", supercilium="眼睛上方的眉纹")
NAMES = {k: PARTS[v] for k, v in PART_ALIASES.items()}
NAMES.update(PARTS)
LABELS = dict(size="体型", colors="主色", behavior="行为", habitat="栖息环境", marks="辨识特征")
ACTIVITY = {"地栖":"地面活动", "水栖":"水中活动", "树栖":"树上活动"}
MATCH, SOME, CONFLICT, MISSING, UNKNOWN = "相符", "部分相符", "矛盾", "未观察", "资料不足"


def chinese(text):
    return re.sub(r"[A-Za-z_]+", lambda m: NAMES.get(m[0], m[0]), str(text))


def values(x):
    return x if isinstance(x, list) else [x] if x else []


def display(x):
    return "、".join(chinese(ACTIVITY.get(v, v)) for v in values(x))


def status(key, seen, ref):
    if not ref:
        return UNKNOWN
    if not seen:
        return MISSING
    if key == "size":
        if seen == "偏小":
            return MATCH if ref in ("微型", "小型") else UNKNOWN
        return MATCH if ref == seen else CONFLICT
    if key in PARTS:
        a, b = [set(x) - set("色、或和") for x in (seen, ref)]
    else:
        a, b = set(values(seen)), set(values(ref))
    if not a or not b:
        return UNKNOWN
    if key == "marks":
        hits = [any(mark == v or mark in v for v in b) for mark in a]
        return MATCH if all(hits) else SOME if any(hits) else UNKNOWN
    if a <= b:
        return MATCH
    if a & b:
        return SOME
    # Lists of activities, habitats and marks are not exhaustive.
    return CONFLICT if key in PARTS or key == "colors" else UNKNOWN


def explain(features, observed, species=None):
    rows = []
    def add(key, label, seen, ref):
        rows.append(dict(label=label, observed=display(seen), reference=display(ref),
                         status=status(key, seen, ref)))
    for key, label in LABELS.items():
        ref = getattr(features, key)
        seen = observed.get(key)
        if key == "colors" and seen and ref:
            # A recorded accent color can support a partial match.
            accents = set("".join(features.part_colors.values()))
            if not set(seen) & set(ref) and set(seen) & accents:
                add(key, label, seen, ref)
                rows[-1].update(status=SOME, reference=display(ref) + "（局部有对应颜色）")
                continue
        add(key, label, seen, ref)
    for key, label in PARTS.items():
        seen = observed.get("part_colors", {}).get(key)
        ref = features.part_colors.get(key)
        if key in ("head","belly","back","wing","tail","beak") or seen or ref:
            add(key, label + "颜色", seen, ref)
    if species is not None:
        for key in ("cues", "denied"):
            for name in observed.get(key, []):
                supported = fieldmarks.CUES[name].supports(species)
                denied = key == "denied"
                rows.append(dict(label=name, observed="明确未见" if denied else "已观察",
                                 reference="有此特征记录" if supported else "缺少对应记录",
                                 status=(CONFLICT if denied else MATCH) if supported else UNKNOWN))
    return rows


def suggestions(candidates, observed, asked):
    birds = [c.species.features for c in candidates[:3]]
    options = []
    for key in ("size", "colors", *PARTS, "behavior", "habitat"):
        if key in observed or key in observed.get("part_colors", {}):
            continue
        refs = [getattr(f, key) if key in LABELS else f.part_colors.get(key) for f in birds]
        refs = [x for x in refs if x]
        def group(x):
            return {x} if key == "size" else set(x)
        score = sum(2 if group(a).isdisjoint(group(b)) else int(group(a) != group(b))
                    for a,b in combinations(refs, 2))
        if not score:
            continue
        if key in ("behavior", "habitat"):
            shared = set.intersection(*(set(x) for x in refs))
            different = list(dict.fromkeys(v for x in refs for v in x if v not in shared))
            if different:
                options.append((key in asked, -1, LABELS[key] + "（留意" + display(different[:3]) + "）"))
            continue
        label = LABELS[key] if key in LABELS else PARTS[key] + "颜色"
        options.append((key in asked or "part:"+key in asked, -score,
                        label + "（" + " / ".join(dict.fromkeys(map(display, refs))) + "）"))
    options.sort(key=lambda x: x[:2])
    return [x[2] for x in options[:3]]
