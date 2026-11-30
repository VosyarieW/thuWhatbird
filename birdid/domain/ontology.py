"""Controlled vocabulary (ontology) for bird features.

Free text is mapped onto this vocabulary before any matching happens, so
probabilities are computed over a stable, closed set of values.
"""

SIZES = ["微型", "小型", "中型", "大型"]

# Reference birds used to help users estimate size, with approximate length.
SIZE_REFERENCES = [
    ("麻雀", "约14cm"),
    ("鸽子", "约32cm"),
    ("乌鸦", "约50cm"),
]

COLORS = ["黑", "白", "灰", "褐", "棕", "红", "橙", "黄", "绿", "蓝", "紫"]

PATTERNS = ["纯色", "条纹", "斑点", "横斑", "斑块"]

BEHAVIORS = ["树栖", "地栖", "水栖", "飞行", "觅食", "鸣叫", "集群", "潜泳", "攀爬", "站立"]

HABITATS = ["树林", "灌丛", "草坪", "水域", "湿地", "建筑", "农田", "空中"]

DIETS = ["食虫", "食谷", "杂食", "食鱼", "食腐", "食蜜", "食果"]

RESIDENCY = ["留鸟", "夏候鸟", "冬候鸟", "过境鸟", "迷鸟"]

SEASONS = ["春", "夏", "秋", "冬"]

TIMES_OF_DAY = ["早晨", "中午", "傍晚", "夜间"]

BODY_PARTS = ["head", "back", "belly", "wing", "tail", "beak", "eye", "leg", "crown"]

GROUPS = ["wild", "domestic_or_introduced"]

COMMONNESS = ["极常见", "常见", "偶见", "罕见"]

# Canonical body parts for part-color matching, plus synonym mapping from the
# (inconsistent) keys produced by the enrichment LLM.
CANONICAL_PARTS = [
    "head", "neck", "back", "belly", "wing", "tail", "beak",
    "throat", "breast", "leg", "eye",
]

PART_ALIASES = {
    "head": "head", "crown": "head", "face": "head", "nape": "head",
    "crest": "head", "ear_tufts": "head",
    "neck": "neck",
    "back": "back", "upperparts": "back", "rump": "back",
    "belly": "belly", "underparts": "belly", "flank": "belly",
    "flanks": "belly", "vent": "belly", "undertail": "belly", "body": "belly",
    "wing": "wing", "wingtip": "wing",
    "tail": "tail", "tail_tip": "tail",
    "bill": "beak", "beak": "beak", "cere": "beak",
    "throat": "throat",
    "breast": "breast", "chest": "breast",
    "leg": "leg", "legs": "leg", "feet": "leg", "foot": "leg",
    "eye": "eye", "eye_ring": "eye", "eye_stripe": "eye", "eyebrow": "eye",
    "supercilium": "eye", "lores": "eye", "moustache": "eye",
    "frontal_shield": "beak",
}

# Prior weight per commonness tier (campus encounter frequency).
COMMONNESS_WEIGHT = {
    "极常见": 1.0,
    "常见": 0.6,
    "偶见": 0.25,
    "罕见": 0.08,
    "": 0.3,  # unknown -> neutral-ish
}

# Queryable dimensions (used for follow-up question selection). Each maps to
# the possible answers we can enumerate for information-gain estimation.
DIMENSIONS = {
    "size": SIZES,
    "colors": COLORS,
    "behavior": BEHAVIORS,
    "habitat": HABITATS,
    "time": TIMES_OF_DAY,
    "vocalization": ["有鸣叫", "无声"],
}


def is_valid_size(v: str) -> bool:
    return v in SIZES


def is_valid_color(v: str) -> bool:
    return v in COLORS


def is_valid_behavior(v: str) -> bool:
    return v in BEHAVIORS


def is_valid_habitat(v: str) -> bool:
    return v in HABITATS


def is_valid_residency(v: str) -> bool:
    return v in RESIDENCY


def validate_color_list(values):
    return [v for v in values if is_valid_color(v)]


def validate_behavior_list(values):
    return [v for v in values if is_valid_behavior(v)]


def validate_habitat_list(values):
    return [v for v in values if is_valid_habitat(v)]
