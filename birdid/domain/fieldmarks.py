"""Curated cues from campus profiles. Missing annotations are not contradictions."""
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Cue:
    pattern: str
    birds: str
    weight: float

    def supports(self, bird):
        return bird.name_cn in self.birds.split()


WOOD = "大斑啄木鸟 星头啄木鸟 棕腹啄木鸟 灰头绿啄木鸟"
CUES = {
    "啄击树干": Cue(r"[啄凿敲].{0,3}(?:树|木)|树干.{0,8}(?:敲击|敲打|凿木|啄洞)", WOOD, 2.9),
    "沿干攀爬": Cue(r"树干.{0,6}(?:爬|攀)|攀.{0,3}树干", WOOD + " 旋木雀 黑头䴓", 1.6),
    "尾下红斑": Cue(r"尾巴?下(?:面|覆羽|方|部)?(?:有|是|呈)?(?:一片|鲜|大)?红|红色?的?尾下覆羽", "大斑啄木鸟 棕腹啄木鸟", 2.5),
    "肩部大白斑": Cue(r"肩.{0,6}白(?:色)?(?:斑|块)", "大斑啄木鸟 喜鹊", 1.6),
    "扇形羽冠": Cue(r"扇(?:形|状)的?(?:羽冠|冠羽)|头.{0,10}扇子|羽冠.{0,6}扇|头.{0,6}像.{0,3}扇子", "戴胜", 4.1),
    "下弯长嘴": Cue(r"(?:嘴|喙).{0,4}长.{0,4}下弯|长.{0,3}下弯.{0,2}[嘴喙]", "戴胜", 1.8),
    "颈侧白点": Cue(r"(?:脖子|颈).{0,10}(?:黑白|白色?|小白)(?:小)?(?:斑点|点)", "珠颈斑鸠", 3.8),
    "帆状饰羽": Cue(r"帆状(?:饰羽|羽|的羽毛)|橙.{0,4}(?:帆|扇子)|翅膀.{0,8}像帆", "鸳鸯", 3.8),
    "针状长尾": Cue(r"尾.{0,6}(?:像针|针状|尖.{0,3}长)|针(?:状|一样|似的).{0,3}尾", "针尾鸭", 3.6),
    "绿色眼罩": Cue(r"绿色?眼罩|眼周.{0,3}绿", "绿翅鸭", 3.9),
    "展翅晾晒": Cue(r"(?:展翅|张开翅膀|展开双翅).{0,5}(?:晒|晾)", "普通鸬鹚", 3.0),
    "白色额甲": Cue(r"白色?额甲|额(?:甲|头).{0,3}白", "白骨顶", 2.1),
    "红色额甲": Cue(r"红色?额甲|额(?:甲|头).{0,3}红", "黑水鸡", 2.1),
    "红色长腿": Cue(r"红色?长腿|长腿.{0,2}红|红嘴红腿", "黑鹳", 1.5),
    "长尖嘴": Cue(r"[嘴喙].{0,2}(?:长.{0,2}尖|尖.{0,2}长)", "普通翠鸟 冠鱼狗", 1.5),
    "上下摆尾": Cue(r"尾.{0,6}上下摆|上下摆.{0,2}尾|摆动长尾", "白鹡鸰 灰鹡鸰 黄鹡鸰 黄头鹡鸰", 2.7),
    "叉尾": Cue(r"尾.{0,6}(?:分叉|分成.{0,3}叉|深叉|鱼尾)|(?:分叉|深叉)的?长?尾", "黑卷尾 家燕 金腰燕 崖沙燕 普通雨燕 白腰雨燕 金翅雀 黑鸢", 1.6),
    "屋檐筑巢": Cue(r"屋檐.{0,5}(?:筑巢|做窝|搭窝)", "家燕 金腰燕", 1.9),
    "红腰": Cue(r"腰部?.{0,2}(?:栗红|橙|红褐)|栗红色?腰", "金腰燕", 2.2),
    "中央尾羽延长": Cue(r"两根.{0,6}长的?尾羽|两根尾羽.{0,3}长", "寿带", 3.7),
    "白眼圈": Cue(r"白色?眼圈|眼睛?.{0,5}白色?圈|眼睛.{0,4}一圈白", "暗绿绣眼鸟 红胁绣眼鸟", 2.8),
    "白色后枕": Cue(r"(?:后脑勺|头后面|后枕|头顶一撮).{0,3}白", "白头鹎", 1.7),
    "红尾端": Cue(r"尾(?:巴|羽)?(?:末端|尖|端).{0,2}红", "小太平鸟", 2.6),
    "黄尾端": Cue(r"尾(?:巴|羽)?(?:末端|尖|端).{0,2}黄", "太平鸟", 2.6),
    "镰刀翅": Cue(r"翅.{0,3}镰刀|镰刀.{0,3}翅", "普通雨燕 白腰雨燕", 2.3),
    "颈侧条纹": Cue(r"(?:脖子|颈).{0,6}黑白条纹", "山斑鸠", 2.4),
    "黑白冠羽": Cue(r"黑白.{0,3}(?:羽冠|冠羽)", "冠鱼狗", 2.7),
    "眼后黑带": Cue(r"眼后.{0,4}黑(?:色)?(?:条|带|纹)", "黑枕黄鹂", 2.4),
    "黄顶黑边": Cue(r"头顶.{0,4}黄.{0,5}两侧黑", "戴菊", 2.6),
    "黄基黑尖": Cue(r"嘴基.{0,3}黄.{0,4}嘴尖黑", "大天鹅", 3.2),
    "红嘴蓝尾": Cue(r"^(?=.*(?:红嘴|嘴巴?是?红|嘴巴?是?鲜红))(?=.*(?:蓝.{0,4}长尾|长尾.{0,4}蓝|尾巴?是?蓝.{0,4}长))", "红嘴蓝鹊", 2.3),
}
NEG = re.compile(r"好像没有|没(?:有)?看(?:到|见|清)|看不清|不确定|不记得|不知道|没有|并非|不是|无(?:明显)?")
DENIALS = {"没有", "并非", "不是", "无", "无明显"}


def parse(text):
    """Mask denied or uncertain cues before the ordinary color extractor."""
    negative = []

    def mask(match):
        clause = match.group()
        neg = NEG.search(clause)
        if neg:
            found = [key for key, cue in CUES.items() if re.search(cue.pattern, clause)]
            if found:
                if neg.group() in DENIALS:
                    negative.extend(found)
                return ""
        return clause

    clean = re.sub(r"(?:(?!但是|而是|但)[^，,。；！])+", mask, text)
    positive = [key for key, cue in CUES.items() if re.search(cue.pattern, clean)]
    if re.search(r"尾巴?下(?:面|覆羽|方|部)?(?:不是|没有)(?:鲜)?红", text):
        negative.append("尾下红斑")
    if re.search(r"(脖子|颈).{0,4}没有(?:白色?|黑白)?斑点", text):
        negative.append("颈侧白点")
    return clean, positive, list(dict.fromkeys(negative))


def supported(bird, obs):
    if any(CUES[k].supports(bird) for k in obs.get("denied", [])):
        return False
    cues = obs.get("cues", [])
    if not cues:
        return True
    if not all(CUES[k].supports(bird) for k in cues):
        return False
    # A single suggestive clue can raise rank but needs corroboration.
    context = obs.get("habitat") or obs.get("behavior")
    colors = len(obs.get("colors", []))
    if "水栖" in obs.get("behavior", []) and "水栖" not in bird.features.behavior:
        return False
    return bool(len(cues) > 1 or (colors >= 2 and (context or obs.get("size") or obs.get("part_colors")))
                or (context and colors and obs.get("size")))


def update(observed, positive, negative):
    for key, new, opposite in (("cues", positive, negative), ("denied", negative, positive)):
        values = [v for v in dict.fromkeys(observed.get(key, []) + new) if v not in opposite]
        if values:
            observed[key] = values
        else:
            observed.pop(key, None)


def score(bird, observed):
    yes = sum(CUES[k].weight for k in observed.get("cues", []) if CUES[k].supports(bird))
    no = sum(CUES[k].weight for k in observed.get("denied", []) if CUES[k].supports(bird))
    return min(4.8, yes) - min(2.6, no)


def detail(ranked, state):
    """Only ask once, when both leaders can be separated by this observation."""
    if len(ranked) < 2 or any(key.startswith("part:") for key in state.asked):
        return None, None
    leaders = {b.name_cn for b, _ in ranked[:2]}
    if (leaders <= set(WOOD.split()) and "大斑啄木鸟" in leaders
            and "棕腹啄木鸟" not in leaders and "尾下红斑" not in state.observed.get("cues", [])
            and "尾下红斑" not in state.observed.get("denied", [])):
        state.pending_part = "尾下"
        return "part:undertail", "尾巴根部下方的羽毛是什么颜色？（没看清可跳过）"
    return None, None


def remove_related_marks(observed, removed):
    """Drop duplicate rule labels when their source cue is withdrawn."""
    linked = {"扇形羽冠": "羽冠", "黑白冠羽": "羽冠", "白眼圈": "白眼圈", "上下摆尾": "上下摆尾"}
    stale = {linked.get(k) for k in removed} - {linked.get(k) for k in observed.get("cues", [])}
    if stale and observed.get("marks"):
        observed["marks"] = [m for m in observed["marks"] if m not in stale]
        if not observed["marks"]:
            del observed["marks"]
