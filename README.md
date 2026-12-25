# THUWhatBird v0.6.1 — 清华校园鸟类识别问答智能体

首页“年度报告”可按年查看个人清华园记录。请先更新 requirements.txt，再使用 [CSV 示例](web/annual-sample.csv) 或 Excel 97–2003 XLS 逐种明细。文件发送到当前服务内存解析，请移除无关个人信息。地点按名称筛选，可确认重名项。统计与隐私说明见 [HANDOFF](HANDOFF.md)。

合并手机会话、候选证据与关键特征评分。图鉴核验及真实样本验证仍在进行。


[原版评测与已知限制](HANDOFF.md) ｜ [团队开发计划 v0.6 至 v0.8](ROADMAP.md)

可试“我在工字厅附近看到一只鸟”。系统会根据核对过的校园环境追问实际落点。

一个基于对话的校园鸟类识别智能体。用户用自然语言描述看到的鸟（如"看到一只黑白相间的鸟"），智能体结合清华校园鸟类名录，给出**候选物种及相对匹配分数**，并通过**主动追问**（颜色、地点、体型、行为）逐步缩小范围，证据不足时保留候选或提示暂时无法识别。

## v0.5.6 关键鉴别特征

试试“在树干上凿木头，黑白相间”，追问尾下颜色时可答“鲜红”或“没看清”。本版新增关键特征加权和否定处理，实验局限及复现方式见 [交接说明](HANDOFF.md)。
## v0.5.5.3 对话与候选证据

输入“棕褐色，很小，在地上觅食”，点“没看清”，再点“对比前三名”。左列为你的观察，其余列为各候选图鉴记录。手机可横向滑动，点图片可放大。相对匹配分数仅供排序。待确认时优先推荐前三名有差异且尚未记录的部位、体型或行为，最多三项。图鉴记录有限，未列出的行为不算矛盾。

快捷选项可直接发送，点观察标签的 × 删除单项。“回退”恢复最近 20 步，包括候选与图片选择。刷新可恢复或清除，默认 24 小时未更新即失效。浏览器只保存会话标识和版本号，请勿分享会话标识。

新版网页向 `/chat` 提交 `revision`，删除单项另传 `remove`。响应中的 `candidates[].evidence` 包含特征名称、观察、图鉴记录及判断，`tips` 为观察建议。回退用 `POST /session/{id}/undo?revision=N`，清除用 `DELETE /session/{id}?revision=N`。

在项目目录运行 `python -X utf8 -m pytest -q birdid/tests` 和 `node scripts/test_web.cjs`。本地无模型服务使用独立数据库，监听 8054 端口时可运行 `node scripts/test_session.cjs`，需安装 Node Playwright 和 Edge。

## v0.5.5 图片反馈和易混种追问

试试“3月看到黑白色的鸟在树上”。在待确认的前三张图下选更像的一张，或选择“都不像”。可随时撤销图片选择，继续描述看到的特征。照片待核，选择只影响排序。易混候选会结合档案追问部位颜色。月份加权为可选实验，默认关闭，复现命令和结果见 [HANDOFF](HANDOFF.md)。

## v0.5.3 识别结果
点击候选照片放大，点击鸟名查看图鉴。两种及以上候选可并排比较前三名的照片、分数、理由与图鉴特征。

## v0.5.2 图鉴
点击封面打开多图图册，再点照片放大。筛选可对比雌雄或年龄的物种。相似鸟种按属名与特征重合推荐，可以手动切换。
新增照片由 iNaturalist 研究级观测提供，标注属于观测记录，非逐图鉴定。含非商业许可，点击每张图的署名查看原始记录。封面见 web/credits.html，新图见 web/gallery.json。
在项目根目录运行 python scripts/gallery.py 仅需用于更新图册。指定中文名可定向补充缺少的标注，例如 python scripts/gallery.py 绿头鸭。
## 功能特性

- **匹配依据**：所有鸟种的归一化分数之和为 100%，页面最多展示前五名。分数尚未经过真实准确率校准。
- **主动追问**：基于信息增益选择最能区分候选鸟种的下一问，而非固定模板
- **语义理解**：LLM 抽取结构化特征 + LLM 语义重排序，能理解"黄嘴""长尾巴""头顶羽冠""凿木头"等自由描述
- **混合推理**：概率由确定性贝叶斯模型计算（可复现、可单测），LLM 只做语言理解与语义排序
- **离线可用**：无 API key 时自动降级为纯规则 + 确定性打分
- **覆盖 208 种**：197 种野生鸟（清华校园名录）+ 11 种家禽/引入种（会标注"非野生"）
- **Web 界面**：FastAPI 后端 + 静态前端，侧边栏「识别 / 图鉴」双视图，内置 208 种鸟类图鉴，点击识别结果可跳转到图鉴对应位置
- **图鉴可扩展**：图片按物种 `id` 命名放入目录即可，缺失自动回退占位图

## 快速开始

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 配置 LLM（二选一）
#    方式 A：写入 .env（已在 .gitignore 中）
#    DEEPSEEK_API_KEY=sk-xxxx
#    DEEPSEEK_BASE_URL=https://llmapi.paratera.com/v1   # 可选，默认 https://api.deepseek.com
#    DEEPSEEK_MODEL=DeepSeek-V4-Flash                   # 可选，默认 deepseek-chat
#    方式 B：设置环境变量
#    set DEEPSEEK_API_KEY=sk-xxxx   (Windows) / export DEEPSEEK_API_KEY=... (Linux)

# 3. 运行命令行版
python -m birdid

# 或运行 Web 版（后端 API + 前端界面，同域托管）
python -m uvicorn birdid.api.main:app --reload
# 浏览器打开 http://127.0.0.1:8000
```

> LLM 走 OpenAI 兼容接口，除 DeepSeek 外也可指向任意兼容服务（如并行智算 `https://llmapi.paratera.com/v1`），只需设置 `DEEPSEEK_BASE_URL` 与 `DEEPSEEK_MODEL`。

## 使用示例

```
你 >> 看到一只黑白相间的鸟

【初步推测】
  1. 喜鹊 11%   黑白相间且常见，肩翼白斑、白腹、长尾符合黑白主色描述
  2. 八哥 7%    黑身白斑，飞行翼上白斑明显，符合黑白相间
  3. 大山雀 6%  有黑白但含黄色腹部，非纯黑白相间

[追问] 它出现在哪里？（树上 / 地上 / 水面 / 建筑）

你 >> 在树上，长尾巴，很大声叫

【初步推测】
  1. 喜鹊 17%   黑白相间、长楔形尾、树栖、叫声响亮，与描述高度吻合
  2. 八哥 8%    黑白配色且树栖鸣叫，但尾较短、无长尾特征
  ...

[追问] 它大概有多大？像麻雀、鸽子还是乌鸦那么大？
```

输入 `quit` / `退出` 结束对话。

## 架构

```
用户输入
  │
  ▼
[特征抽取]  LLM 结构化抽取（受控词表），失败降级规则引擎
  │          size / colors / part_colors / behavior / habitat / marks
  ▼
[贝叶斯打分]  先验(校园常见度 × 季节) × 似然(各特征匹配) → 后验
  │           归一化：softmax，概率和 = 100%（纯 Python，可复现）
  ▼
[LLM 重排序]  对确定性前 K 名，用 LLM 语义比对完整档案，产出相关性分 + 理由
  │           融合：在已评分的候选内按 λ 线性混合，保留该子集总分
  ▼
[决策]        有把握时给出结论，否则追问、列出待确认候选或说明信息不足
```

职责边界：**所有概率计算是确定性代码**（`domain/bayes.py`），不依赖网络、可单测；DeepSeek 只负责「语言理解」（特征抽取）与「语义排序」（重排序）。

## Web 应用

Web 版由 **FastAPI 后端**（`birdid/api/`）与**纯静态前端**（`web/`）组成，前端与 API 同域托管（后端挂载 `web/` 静态目录）。

### 后端 API

| 方法 | 路径 | 说明 |
|------|------|------|
| `POST` | `/session/new` | 新建会话，返回 `session_id` |
| `POST` | `/chat` | 识别一轮：`{session_id, message}` → `{phase, reason, message, candidates[], question, confidence}` |
| `GET` | `/session/{id}` | 会话历史与当前轮次 |
| `GET` | `/species` | 全部 208 种图鉴条目 |
| `GET` | `/health` | 健康检查（LLM 可用性、物种数） |

- **升级注意**：v0.3 的 `result` 已拆分。收到 `identified` 才显示识别结果，`uncertain` 只展示待确认候选，`unknown` 清空旧结果，`followup` 显示追问。各状态均有可显示的 `message` 和机器可读的 `reason`。请同步更新前后端。
- 每条消息 1–500 字符。HTTP 429 时根据 `Retry-After` 秒数重试。默认调用上限和模型降级见 [HANDOFF.md](HANDOFF.md)。
- 会话为匿名 `session_id`（SQLite 默认保存 24 小时，详见 HANDOFF.md 第 5 节）
- `candidates[]` 每个元素含 `id / name_cn / name_sci / probability / reasons / protected / iucn`
- `id` 为稳定键（学名大写下划线，如 `PICA_SERICA`），用于前端跳转图鉴

### 前端界面

- **侧边栏**：品牌 + 「识别 / 图鉴」导航（`nav-item`）+ 底部新会话按钮
- **识别视图**：顶部固定结果面板（横向候选卡：概率条 + 依据 + 保护等级/IUCN 徽标）+ 聊天区（仅对话与追问）+ 底部输入框
- **图鉴视图**：搜索（中文名/别名/学名/英文名子串）+ 筛选（野生/非野生、常见度、居留型）+ 网格卡片；卡片可展开查看体型/主色/行为/栖息地/食性/叫声/辨识特征/居留型
- **分组**：图鉴内分「野生鸟类」「家禽 / 非自然分布」两个区块，排序为野生在前 → 常见度（极常见优先）→ 中文名
- **结果跳转**：点击识别结果卡片 → 切换到图鉴 → 清空筛选 → 滚动定位到对应鸟种并高亮闪烁

### 图鉴图片约定

- 图片按物种 `id` 命名放入 `web/images/`，如 `PICA_SERICA.jpg`
- 缺失或加载失败自动回退 `web/images/placeholder.svg`
- 补图只需按 `id` 命名丢入目录，零代码改动

### 部署

- 本地：`python -m uvicorn birdid.api.main:app --reload`
- 容器：已提供 `Dockerfile`（入口 `uvicorn birdid.api.main:app`）与 `.dockerignore`；生产环境用环境变量 `DEEPSEEK_API_KEY` 注入密钥，`.env` 与缓存文件不入镜像

## 核心算法

### 1. 受控词表（ontology）

自由文本先映射到统一词表，保证匹配可靠：

| 维度 | 取值 |
|------|------|
| 体型 | 微型 / 小型 / 中型 / 大型 |
| 颜色 | 黑 / 白 / 灰 / 褐 / 棕 / 红 / 橙 / 黄 / 绿 / 蓝 / 紫 |
| 行为 | 树栖 / 地栖 / 水栖 / 飞行 / 觅食 / 鸣叫 / 集群 / 潜泳 / 攀爬 / 站立 |
| 栖息地 | 树林 / 灌丛 / 草坪 / 水域 / 湿地 / 建筑 / 农田 / 空中 |
| 部位 | head / neck / back / belly / wing / tail / beak / throat / breast / leg / eye |
| 居留型 | 留鸟 / 夏候鸟 / 冬候鸟 / 过境鸟 / 迷鸟 |
| 常见度 | 极常见 / 常见 / 偶见 / 罕见 |

### 2. 贝叶斯概率模型（`domain/bayes.py`）

- **先验** `P(species) = 校园常见度权重 × 季节因子`
  - 常见度权重：极常见 1.0 / 常见 0.6 / 偶见 0.25 / 罕见 0.08
  - 季节因子：留鸟=1；候鸟当季=1、反季=0.35
- **似然** 每个已观察特征：
  - 颜色：Jaccard 相似度（惩罚多报/漏报的颜色）
  - 行为/栖息地：coverage（物种"能做"即匹配，不惩罚能力多于观察）
  - 体型：二值匹配，失配给惩罚（非 0，防止一次口误清空候选）
  - 部位颜色 / 特征(marks)：字符+bigram 重叠匹配
- **后验** `∝ 先验 × Π 似然` → softmax 归一化

### 3. LLM 重排序（`dialogue/reranker.py`）

确定性打分的前 K=15 名连同完整档案（名/体型/主色/行为/栖息地/**叫声/特征**/居留型）交给 LLM，返回每个候选的相关性分与一句理由，再与确定性分布融合：

```
M = 获得模型评分的候选原始总分
final_i = λ × 原分数_i + (1-λ) × M × 相关性_i / 相关性之和
```

其余候选保持原分数。没有有效正分时保留原始排序。λ 默认为 0.5，可通过 `Engine(rerank_lam=...)` 调整；`λ=1` 只采用确定性分数，关闭重排需另设 `rerank=False`。

### 4. 信息增益追问（`domain/question.py`）

根据当前候选与已知标签估算信息增益。只有具备有效线索、首选达到 70%、领先第二名至少 10 个百分点且显著特征有档案支持时才给出定论。遇到连续两次跳过、无可用问题或达到轮数上限时，按线索是否充足返回待确认或未知。

## 数据管线

原始数据 → 清洗 → 补全 → 结构化，全部在 `scripts/enrich/`，产物在 `birdid/knowledge/data/`：

| 脚本 | 作用 | 产物 |
|------|------|------|
| `parse.py` | 解析 `bird1.csv`/`bird2.csv`，规范化表头、拆别名、解析备注为出现记录 | `records.json` |
| `residency.py` | DeepSeek 批量生成居留型（留鸟/候鸟等） | `residency.json` |
| `commonness.py` | DeepSeek 批量生成校园常见度 | `commonness.json` |
| `features.py` | DeepSeek 批量生成特征档案 | `features.json` |
| `refine_colors.py` | 重生成"主色"（2-3 种），去掉次要色斑 | `features.json` |
| `build.py` | 合并以上 → 最终知识库 | `species.json` |

> 注意：原始备注记录的是"值得记录"的稀见鸟，与常见度**反相关**，故常见度用独立字段而非由记录数推导。

## 评测

默认对比首轮、首次首选命中即停和引擎自行停止。离线评测使用知识库模拟用户回答。

```bash
python birdid/eval/evaluate.py --offline --report report.json
python birdid/eval/evaluate.py --offline --legacy --mode actual
```

60 条离线样例自行停止后，首选命中 21 条，前三命中 36 条，3 条给出定论，57 条待确认。分母、局限与线上评测说明见 [HANDOFF.md](HANDOFF.md)。

## 目录结构

```
birdid/
├── __main__.py              # python -m birdid 入口
├── domain/                  # 纯函数，无 IO/LLM
│   ├── ontology.py          #   受控词表
│   ├── species.py           #   物种数据模型（Pydantic 校验）
│   ├── bayes.py             #   贝叶斯打分 + 归一化
│   └── question.py          #   信息增益选下一问
├── extraction/
│   ├── rules.py             #   规则抽取（离线兜底）
│   └── llm_extractor.py     #   DeepSeek 结构化抽取
├── knowledge/
│   ├── loader.py            #   加载 species.json
│   └── data/                #   records/features/residency/commonness/species.json
├── dialogue/
│   ├── state.py             #   会话状态（含序列化）
│   ├── engine.py            #   编排：抽取→打分→重排→决策
│   └── reranker.py          #   LLM 重排序 + 融合
├── llm/client.py            #   DeepSeek 客户端（OpenAI 兼容，JSON 模式）
├── api/                     #   FastAPI 后端
│   ├── main.py              #     app + 端点 + 静态挂载
│   ├── schemas.py           #     请求/响应模型
│   └── store.py             #     SQLite 会话存储
├── cli/main.py              #   命令行界面
├── eval/                    #   评测集 + 评测脚本 + 缓存
└── tests/                   #   Python 单元与接口测试

web/                         # 静态前端（无构建）
├── index.html               #   侧边栏 + 识别/图鉴视图
├── style.css
├── app.js                   #   交互逻辑 + 图鉴渲染 + 跳转
└── images/
    └── placeholder.svg      #   占位图
```

## 配置

关键参数集中在 `Engine` 构造参数中：

| 参数 | 默认 | 说明 |
|------|------|------|
| `confidence_threshold` | 0.70 | 首选最低匹配分数 |
| `min_margin` | 0.10 | 首选与第二名的最低分差 |
| `max_skips` | 2 | 连续跳过次数上限 |
| `max_turns` | 10 | 自动追问停止的总轮数，含首轮 |
| `temperature` | 0.6 | softmax 锐度（<1 更尖锐） |
| `rerank` | True | 是否启用 LLM 重排序 |
| `rerank_lam` | 0.5 | 融合权重（0=全信 LLM，1=纯确定性） |
| `rerank_top_k` | 15 | 重排序候选数 |

## 测试

```bash
python -m pytest birdid/tests/ -v
node scripts/test_web.cjs
```

测试覆盖：概率归一化、颜色/体型/季节/常见度打分、信息增益选问、规则抽取、引擎流程、重排序融合（λ=1 行为不变、概率和恒 1）、知识库加载。

## 许可与数据来源

- 鸟种名录来自 `bird1.csv`（野生鸟）/`bird2.csv`（家禽及非自然分布），含观察记录与国家保护等级、IUCN 等级
- 208 种基础档案由学校动物协会同学和老师制作审核。图鉴根据校园反馈将鸳鸯、沼泽山雀和大斑啄木鸟列为常见。评分仍使用 v0.5.0 基线，详见[五年观测核对](HANDOFF.md)。
