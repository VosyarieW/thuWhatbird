# THUWhatBird - 校园鸟类识别问答智能体

## 1. 项目概述

一个基于对话的校园鸟类识别智能体。用户通过自然语言描述观察到的鸟类特征（如"黑白相间的鸟"），智能体结合校园鸟类知识库给出推测物种及概率，并主动引导用户补充时间、地点、行为等关键特征，逐步缩小范围完成识别。

**核心价值：** 零门槛鸟类识别体验，像跟生物老师对话一样有趣。

---

## 2. 技术架构

```
┌──────────────────────────────────────────────┐
│               用户交互层 (CLI/API)              │
│         自然语言输入 ↔ 自然语言输出              │
└──────────────────────┬───────────────────────┘
                       │
┌──────────────────────▼───────────────────────┐
│             对话管理与推理引擎                   │
│  ┌────────────┐  ┌─────────────────────────┐  │
│  │ 对话状态管理 │  │ 多轮推理 & 追问策略       │  │
│  │ (Conversation│  │ (Feature Extraction,     │  │
│  │  State)     │  │  Bayesian Update)        │  │
│  └────────────┘  └─────────────────────────┘  │
└──────────────────────┬───────────────────────┘
                       │
┌──────────────────────▼───────────────────────┐
│               核心处理层                        │
│  ┌────────────┐  ┌─────────────────────────┐  │
│  │ LLM 推理层 │  │ 特征提取 & 匹配引擎        │  │
│  │ (结构化     │  │ (规则 + 向量检索)         │  │
│  │  Prompt)    │  │                         │  │
│  └────────────┘  └─────────────────────────┘  │
└──────────────────────┬───────────────────────┘
                       │
┌──────────────────────▼───────────────────────┐
│               数据层                           │
│  ┌────────────┐  ┌─────────────────────────┐  │
│  │ 校园鸟类     │  │ 特征向量索引             │  │
│  │ 知识库       │  │ (可选，初期可省略)        │  │
│  │ (JSON/CSV)  │  │                         │  │
│  └────────────┘  └─────────────────────────┘  │
└──────────────────────────────────────────────┘
```

### 2.1 技术选型

| 组件 | 选择 | 理由 |
|------|------|------|
| 语言 | Python 3.11+ | AI生态最完善，vibecoding友好 |
| LLM | OpenAI GPT-4o / 阿里通义千问 | 结构化输出、中文能力强 |
| 知识库 | JSON + Python | 零依赖，轻量快速启动 |
| 对话管理 | 状态机 (自定义) | 逻辑清晰，易于调试 |
| 界面 | CLI + 可选 Web (FastAPI) | 先CLI验证，快速迭代 |
| 部署 | pip installable package | 校园内网可部署 |

### 2.2 核心设计原则

1. **数据驱动 > 纯LLM**：鸟类识别不依赖LLM的"常识"，而是基于结构化知识库检索+LLM推理
2. **渐进式追问**：每次只问1个问题，用户体验不压抑
3. **概率可解释**：每个概率都有明确的特征依据
4. **校园场景优先**：先覆盖校园常见鸟种30-50种

---

## 3. 知识库设计

### 3.1 鸟类数据模型

```json
{
  "species_id": "HUANGBNZ",
  "name_cn": "黄腹蓝鹟",
  "name_en": "Yellow-bellied Flycatcher",
  "category": "鸣禽",
  "common_on_campus": true,
  "features": {
    "size": "小型(12-14cm)",
    "color": {
      "head": "蓝色",
      "back": "橄榄绿",
      "belly": "黄色",
      "wing": "暗色",
      "distinctive": "白色眼圈"
    },
    "beak": "短而直",
    "behavior": ["树栖", "捕食昆虫", "鸣叫频繁"],
    "habitat": "树林、灌丛",
    "season": "夏候鸟(5-9月)",
    "voice": "清脆滴嘟声"
  },
  "campus_hotspots": ["图书馆后山", "学五草坪", "未名湖边"],
  "similar_species": ["TLMNZ", "QGMJ"]
}
```

### 3.2 特征维度定义

| 维度 | 可选值 | 提问策略 |
|------|--------|----------|
| 体型 | 大型/中型/小型/微型 | "鸽子大小还是麻雀大小？" |
| 颜色 | 主色+配色组合 | "主要是什么颜色？" |
| 行为 | 树栖/地栖/水栖/飞行中/站立 | "它主要在做什么？" |
| 叫声 | 鸣叫/无声/杂音 | "它叫了吗？什么声音？" |
| 时间 | 早晨/中午/傍晚 | "什么时候看到的？" |
| 地点 | 树上/地上/水面/空中 | "在哪里看到的？" |
| 食性 | 食虫/食谷/杂食 | 追问行为推断 |
| 特征 | 冠/尾长/斑纹/眼圈等 | "有什么特别明显的特征？" |

### 3.3 校园常见鸟类（首批30种）

按出现频率分级：
- **A档（极常见）**：麻雀、喜鹊、乌鸫、白头鹎、灰喜鹊
- **B档（常见）**：珠颈斑鸠、大斑啄木鸟、伯劳、棕头鸦雀、红胁蓝尾鸲
- **C档（偶见）**：戴胜、翠鸟、啄木鸟科、白鹡鸰

数据文件位置：`data/birds.json`

---

## 4. 对话引擎设计

### 4.1 对话状态机

```
[START] → [COLLECTING_FEATURES] → [IDENTIFYIFYING] → [RESULT] → [FOLLOWUP?]
  │           │                    │              │          │
  │           │                    │              │          └─ 是 → [COLLECTING_FEATURES]
  │           │                    │              │          └─ 否 → [END]
  │           │                    │              │
  │           │                    │              └─ 用户满意 → [END]
  │           │                    │
  │           │                    └─ 置信度 < 阈值 → 继续追问
  │           │                    └─ 置信度 >= 阈值 → 输出结果
  │           │
  │           └─ 特征不足 → 追问缺失特征
  │
  └─ 用户首次输入 → 解析特征 → 开始匹配
```

### 4.2 推理流程

```python
async def reason(user_input: str, conversation_state: ConversationState) -> Response:
    # Step 1: 特征提取 (LLM结构化输出)
    features = extract_features(user_input)  # {"colors": ["黑白"], "size": None, ...}
    
    # Step 2: 更新对话状态
    conversation_state.update(features)
    
    # Step 3: 知识库检索
    candidates = knowledge_base.filter(conversation_state.features)
    
    # Step 4: 概率计算
    scores = calculate_probabilities(candidates, conversation_state.features)
    
    # Step 5: 决策
    top1 = scores[0]
    if top1.probability >= CONFIDENCE_THRESHOLD:  # 0.7
        return format_result(scores[:3], confidence="high")
    elif needs_more_features(conversation_state):
        question = generate_followup_question(conversation_state)
        return format_question(question)
    else:
        return format_result(scores[:3], confidence="low", suggestion=next_question)
```

### 4.3 概率计算策略

采用**加权特征匹配 + LLM重排序**的混合策略：

1. **初级过滤**：基于硬性特征排除（如季节、体型）
2. **加权打分**：颜色(30%) + 体型(20%) + 行为(20%) + 时间地点(20%) + 叫声(10%)
3. **LLM重排序**：对Top 10候选用LLM做语义推理微调排序
4. **贝叶斯更新**：每轮新特征加入后重新计算后验概率

### 4.4 追问策略引擎

```python
def generate_followup_question(state: ConversationState) -> str:
    missing = state.missing_features()  # 还没问的特征维度
    
    # 优先级排序：区分度高的先问
    priority = rank_by_discriminative_power(missing)
    
    for feature in priority:
        if not state.asked(feature):
            return build_question(feature, context=state.context)
    
    # 如果都问过了但仍然不确定
    return "目前信息还不足以确定，你还能想起其他细节吗？"
```

追问优先级（区分度从高到低）：
1. 叫声/行为模式（区分度最高）
2. 地点+时间（缩小季节和栖息地范围）
3. 体型+颜色细节
4. 特殊特征（冠、尾、眼圈等）

---

## 5. 系统模块设计

### 5.1 项目结构

```
thuwhatbird/
├── main.py                    # 入口
├── config.py                  # 配置（API key、阈值等）
├── data/
│   ├── birds.json             # 校园鸟类知识库
│   └── questions.json         # 追问模板库
├── core/
│   ├── __init__.py
│   ├── knowledge_base.py      # 知识库管理 & 特征过滤
│   ├── feature_extractor.py   # LLM特征提取
│   ├── reasoner.py            # 推理引擎 & 概率计算
│   ├── conversation.py        # 对话状态机
│   └── prompter.py            # Prompt模板管理
├── api/
│   └── openai_client.py       # LLM调用封装
├── cli/
│   └── app.py                 # 命令行交互界面
├── tests/
│   ├── test_knowledge_base.py
│   ├── test_reasoner.py
│   └── test_conversation.py
├── requirements.txt
└── README.md
```

### 5.2 核心模块职责

**`knowledge_base.py`**
- 加载鸟类JSON数据
- 提供 `filter(features)` 方法：返回符合条件的候选列表
- 提供 `get_by_id(species_id)` 方法

**`feature_extractor.py`**
- 调用LLM将用户自然语言转换为结构化特征字典
- Prompt示例："从用户描述中{'text': '黑白相间的鸟'}提取以下字段: size, colors[], behavior[], location, time"

**`reasoner.py`**
- 维护候选池和分数
- `calculate_probabilities()` 加权打分
- `rank_candidates()` 排序

**`conversation.py`**
- ConversationState 对象：存储已收集的特征、用户历史、当前阶段
- `missing_features()` 计算还缺什么
- `progress()` 返回当前识别进度 (0-100%)

**`prompter.py`**
- 管理所有Prompt模板
- 支持动态插入知识库数据
- 追问模板可配置

---

## 6. Prompt 设计

### 6.1 特征提取 Prompt

```
你是一个鸟类观察专家。请从用户的自然语言描述中提取以下结构化信息：

用户描述：{user_input}

请提取：
1. 颜色（primary_color, secondary_color, distinctive_marks）
2. 体型（size: 小型/中型/大型/未知）
3. 行为（behavior: 树栖/地栖/水栖/飞行/站立/觅食）
4. 地点（location: 树上/地上/水面/空中/校园哪个区域）
5. 时间（time: 早晨/中午/傍晚/夜间/未知）
6. 叫声（vocalization: 有/无/描述）
7. 其他特征（other_distinctive_features）

输出JSON格式，只输出确定的信息，不确定的字段设为null。
```

### 6.2 推理 + 追问 Prompt

```
你是一个校园鸟类识别助手。

当前已收集的观察特征：
{conversation_state.features}

候选鸟类及其匹配分数：
{candidates_with_scores}

请完成以下任务：
1. 如果最高分>70%，给出识别结果和理由
2. 如果最高分<70%，选择最能区分候选鸟类的1个问题追问用户
3. 用友好、专业但活泼的语气回答

注意：
- 不要一次性问太多问题
- 每次追问要有具体选项引导用户回答
- 引用用户之前提到的细节让对话连贯
```

---

## 7. 用户体验流程示例

```
用户：我看到了一只黑白相间的鸟

智能体：
🔍 我在扫描校园鸟类数据库...

目前最可能的候选：
1. 灰喜鹊 — 45% (黑白配色常见，校园极多见)
2. 白头鹎 — 25% (头部白色，身体深色)
3. 鹊鸲 — 15% (黑白分明)

为了更准确，能告诉我更多吗？
👉 它主要在树上还是地上活动？

用户：好像在树枝上站着叫

智能体：
好的，树栖+鸣叫让我更确定了！

更新后的推测：
1. 白头鹎 — 52% (常在树上鸣叫，头部白色特征明显)
2. 灰喜鹊 — 30% (也在树上但更爱在地上觅食)

再帮我一个忙：
👉 你是在校园的哪个区域看到的？
```

---

## 8. 迭代计划

### Phase 1: MVP（1-2周）
- [ ] 搭建项目结构
- [ ] 实现30种校园鸟类知识库
- [ ] 实现CLI对话界面
- [ ] 实现基本特征提取 + 概率匹配
- [ ] 实现1-2轮追问逻辑

### Phase 2: 增强（2-3周）
- [ ] LLM结构化特征提取
- [ ] 贝叶斯概率更新
- [ ] 追问策略引擎
- [ ] 识别历史记录
- [ ] 语音输入支持（可选）务

### Phase 3: 扩展（3-4周）
- [ ] Web界面 (FastAPI + 简单前端)
- [ ] 图像识别辅助（可选）
- [ ] 社区鸟类图谱
- [ ] 季节性推荐
- [ ] 校园观鸟地图

---

## 9. 配置文件设计

```yaml
# config.yaml
app:
  name: "THUWhatBird"
  version: "0.1.0"
  language: "zh-CN"

llm:
  provider: "openai"  # openai | dashscope | local
  model: "gpt-4o-mini"
  api_key_env: "OPENAI_API_KEY"
  temperature: 0.3     # 低温度保证推理准确性

recognition:
  confidence_threshold: 0.70
  max_candidates: 5
  max_turns: 10

data:
  birds_file: "data/birds.json"
  questions_file: "data/questions.json"

display:
  show_confidence_bar: true
  show_reasons: true
  emoji_enabled: true
```

---

## 10. 关键API设计

```python
# 核心接口
class BirdIdentifier:
    """鸟类识别主类"""
    
    def __init__(self, config: Config):
        self.kb = KnowledgeBase(config.data.birds_file)
        self.conversation = ConversationState()
        self.reasoner = Reasoner(self.kb)
        self.extractor = FeatureExtractor(config.llm)
    
    def process_message(self, user_input: str) -> IdentificationResult:
        """处理单条用户消息，返回识别结果或追问"""
        pass
    
    def reset(self):
        """重置对话状态"""
        pass
    
    def get_status(self) -> dict:
        """获取当前识别进度"""
        pass

class ConversationState:
    """对话状态管理"""
    features: dict          # 已收集的特征
    candidates: list        # 当前候选列表
    scores: list            # 候选概率
    turn_count: int         # 对话轮次
    history: list           # 对话历史
    
    def missing_features(self) -> list:
        """返回尚未收集的特征维度"""
        pass
    
    def progress(self) -> float:
        """返回识别进度 0-1"""
        pass
```

---

## 11. 数据校验与鲁棒性

- 用户输入无法理解时：用追问模板引导，而非报错
- 知识库中没有匹配时：诚实告知，并提供"最接近"的结果
- 概率相同时：随机选择+提示"需要更多信息区分"
- 连续追问3轮仍无进展时：给出"最可能的Top3"并建议用户自行比对

---

## 12. 依赖管理

```txt
# requirements.txt
openai>=1.0.0           # LLM调用
httpx>=0.25.0           # HTTP客户端
pyyaml>=6.0             # 配置文件
click>=8.0              # CLI框架 (可选)
rich>=13.0              # 终端美化输出
```

---

## 13. 测试策略

| 测试类型 | 覆盖范围 | 工具 |
|----------|----------|------|
| 单元测试 | 知识库过滤、概率计算、状态机 | pytest |
| 集成测试 | 完整对话流程模拟 | pytest + mock |
| Prompt测试 | 特征提取准确性 | 人工验证 + 断言 |
| 端到端 | 从模糊描述到识别完成 | 手动测试 |

---

## 附录：首批30种校园鸟类清单

| 编号 | 中文名 | 学名 | 类别 | 常见度 |
|------|--------|------|------|--------|
| 1 | 麻雀 | Passer montanus | 雀形目 | A |
| 2 | 喜鹊 | Pica pica | 雀形目 | A |
| 3 | 乌鸫 | Turdus merula | 雀形目 | A |
| 4 | 白头鹎 | Pycnonotus sinensis | 雀形目 | A |
| 5 | 灰喜鹊 | Cyanopica cyanus | 雀形目 | A |
| 6 | 珠颈斑鸠 | Streptopelia chinensis | 鸽形目 | B |
| 7 | 大斑啄木鸟 | Dendrocopos major | 啄木鸟科 | B |
| 8 | 伯劳 | Lanius cristatus | 雀形目 | B |
| 9 | 棕头鸦雀 | Paradoxornis webbianus | 雀形目 | B |
| 10 | 红胁蓝尾鸲 | Tarsiger cyanurus | 鹟科 | B |
| ... | ... | ... | ... | ... |
| 30 | 戴胜 | Upupa epops | 犀鸟目 | C |
