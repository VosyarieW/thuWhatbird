# THUWhatBird v0.5.1 交接说明

本版基于 [feature/v0.5 的 9f78f18b](https://git.tsinghua.edu.cn/caoxy23/thuwhatbird/-/commit/9f78f18b48e2ab63d0e86686f574e394900b6879)。208 种基础档案由学校动物协会同学和老师制作审核。原始档案和识别先验未修改。

## 五年观测核对

[中国观鸟记录中心](https://www.birdreport.cn/home/search/page.html)公开页面，2026 年 12 月 21 日查询。北京市海淀区，地点“清华大学”模糊查询，郑四名录，按观测日期取蓝色统计项。感谢记录者与平台。使用数据请遵守[平台协议](https://www.birdreport.cn/home/terms/page.html)。[鸟种月表](docs/campus-monthly.csv)与[月份汇总](docs/campus-months.csv)仅作开发核对，不进入运行时。未收录用户、精确位置、报告编号或原始报告。

|年|报告|鸟种|记录|鸳鸯|沼泽山雀|大斑啄木鸟|
|---|---:|---:|---:|---:|---:|---:|
|2022|64|108|748|20|25|18|
|2023|87|102|1174|30|48|43|
|2024|127|100|1344|49|52|42|
|2025|197|107|2008|68|83|63|
|2026 截至 12 月 21 日|340|126|5247|185|211|167|

按平台鸟种编号合并得 153 项。每年逐种加总与该年清单一致。2022 年 6、7、12 月没有报告，鸟种月表留空。其余月份的零表示该清单未列出该鸟。记录次数不代表个体数、独立调查数或出现概率。地点关键词包含附中及边界等结果，汇总表缺少逐条定位信息，不能据此扩充校本部名录。暂不处理五种未直接匹配项。

2026 年 340 份蓝色报告的鸟种数合计 5088，与蓝色鸟种表的 5247 次相差 159。另列的 15 份红色报告共 232 种次，红色记录 79 条。两侧合计仍差 6（5326 对 5320）。差异只出现在有红色报告的 8 个月。混合报告与同种多条记录可能影响计数，未逐条证实。不能将 5247 除以 340 作为检出率，也不将红色数据并入月表。

校园反馈显示鸳鸯在荷塘尤其常见，沼泽山雀可见两三只或成群，大斑啄木鸟通常少于五只。这些是个人观察，不设数量上限。图鉴将三种均列为常见。试将三种先验从 0.25 提到 0.60，60 题中性首选从 28 降至 27，冬季从 24 降至 22。故暂将图鉴标签与识别先验分开，留待独立样本验证。牡丹园、文北楼仅用于识别地名和通用追问，不指定生境。

## v0.5.0 基线

基于 [feature/v0.4 的 57a61b81](https://git.tsinghua.edu.cn/caoxy23/thuwhatbird/-/commit/57a61b8125aaf8ce4d3c56641c3a76ab402edc73)。以下是当前行为，后附原版 v0.4 交接全文供追溯。启动方式与 API 状态不变。见 [后续计划](ROADMAP.md) 和 [开发前基线](docs/v0.5-development.md)。

## 校园识别与核对规则

[地点数据](birdid/campus.json) 来自小组核对表。18 条原样确认和 12 条已修订但两栏留空都保留原标签。8 条使用修订值整体替换。紫操和西操明确暂不归类，保留人造草面等追问选项。未导入核对人、日期或原始工作簿。备注只供维护者阅读。

保留各行编号。同名地点合并追问选项，优先匹配长名称。校河南北分界待核，未据此划分地理坐标。地点用于追问，不将周边环境直接当作观察证据。只说工字厅时可问水面或树上，回答树上才使用该线索。旧会话缺失地点和待答部位时按空处理。

规则新增复合部位色、翼斑、羽冠、长尾和悬停等。排序对倒序复合色视为同色，局部包含的权重降低。首选显著特征缺乏支持时保留候选。基础维度用尽后最多追加一次部位色追问，短答可跨请求解析。仍可能误解复杂否定和多部位组合。

## 离线验收

| 初始季节 | 首轮首选 | 实际停止首选 | 前三 | 重排前召回 15 | 定论 | 错误定论 | 平均轮数 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 中性 | 19/60 | 28/60 | 43/60 | 58/60 | 5 | 0 | 3.50 |
| 冬 | 17/60 | 24/60 | 37/60 | 55/60 | 7 | 0 | 3.45 |

原 208 种和 60 条样例未改。新增部位追问在评测里统一回答没看清。中性组平均轮数从 2.75 升至 3.50。v0.5.1 扩充到 51 组地名对照，特征变化为 0。开发使用过这些样例，不能推算真实准确率。尚未完成独立留出集校准、真实在线模型对照与容器验收。

运行 58 项 Python 测试和前端模拟测试的方法见下方原文。另可运行以下诊断命令。

```bash
python -m birdid.eval.campus_probe
python birdid/eval/evaluate.py --offline --diagnostics --report ../neutral.json
python birdid/eval/evaluate.py --offline --season 冬 --diagnostics --report ../winter.json
```

---

## 历史归档，以下为 v0.4 原文

# THUWhatBird 项目交接文档（供接力 Agent 使用）

> 本文档面向接手本项目的队友/Agent，说明「这是什么、怎么跑起来、代码在哪、现在什么状态、接下来该做什么」。
> 2026-12-16 · v0.4.0。基于清华 GitLab [feature/v0.3 的 62272681](https://git.tsinghua.edu.cn/caoxy23/thuwhatbird/-/commit/622726812416d7bfd46467189564b3c6841ec6c2) 开发。参阅[版本更新记录](CHANGELOG.md)和[原版 v0.3 交接文档](docs/handoffs/HANDOFF_v0.3.md)。

---

## 1. 项目是什么

一个**基于对话的清华校园鸟类识别智能体**。用户用自然语言描述看到的鸟，系统结合 208 种校园鸟类知识库，给出**带相对匹配分数的候选物种**，并通过**主动追问**逐步缩小范围，证据不足时保留待确认候选或提示暂时无法识别。

- 技术栈：Python 3.11 · FastAPI（后端）· 原生 JS（前端，无构建）· DeepSeek（OpenAI 兼容 LLM）· Pydantic v2
- 形态：CLI（`python -m birdid`）+ Web（FastAPI 同域托管 `web/` 静态前端）+ Dockerfile 可容器化
- 核心设计原则：**所有概率由确定性代码计算（可复现、可单测），LLM 只做语言理解（抽取）与语义排序（重排）**

---

## 2. 快速上手（先跑通，再改）

```bash
# 1) 安装依赖（建议 venv）
pip install -r requirements.txt

# 2) 配置 LLM（二选一）
#    a. 复制 .env.example 为 .env，填入 key（.env 已在 .gitignore）
#    b. 或用环境变量：
#       DEEPSEEK_API_KEY=sk-xxx
#       DEEPSEEK_BASE_URL=https://llmapi.paratera.com/v1   # 可选，默认 https://api.deepseek.com
#       DEEPSEEK_MODEL=DeepSeek-V4-Flash                    # 可选，默认 deepseek-chat

# 3) 跑命令行版
python -m birdid

# 4) 跑 Web 版（后端 API + 前端，同域托管）
python -m uvicorn birdid.api.main:app --reload
#    浏览器打开 http://127.0.0.1:8000

# 5) 跑测试（46 项，包含 API 与模拟故障）
python -m pytest birdid/tests/ -v

# 6) 跑评测（默认以下命令为离线模式）
node scripts/test_web.cjs
python birdid/eval/evaluate.py --offline --legacy
python birdid/eval/evaluate.py --offline
```

> 注意：`llm/client.py` 自己实现了一个极简 `.env` 解析器（`_load_env`），会处理 UTF-8/BOM 与 UTF-16（PowerShell 默认），**不要**随意换成 `python-dotenv` 而不检查该行为。

---

## 3. 架构与目录

```
用户输入 → [特征抽取] → [贝叶斯打分] → [LLM 重排序] → [决策: 结论 or 信息增益追问]
```

| 层 | 模块 | 职责 | 关键点 |
|---|---|---|---|
| 领域核心（纯函数，无 IO/LLM） | `birdid/domain/bayes.py` | 先验×似然 → softmax 后验 | 重排前的全量分数，可单测 |
| | `birdid/domain/ontology.py` | 受控词表 + 部位别名归一化 | 词表是匹配的「锚」 |
| | `birdid/domain/question.py` | 期望信息增益选下一问 | 按融合后候选概率估算答案分布 |
| | `birdid/domain/species.py` | 物种/特征 Pydantic 模型 + 词表校验 | 加载时归一化 part_colors |
| 特征抽取 | `birdid/extraction/llm_extractor.py` | LLM 结构化抽取，失败降级规则 | 温度 0.0，JSON 模式 |
| | `birdid/extraction/rules.py` | 纯规则离线兜底 | 关键词→词表映射 |
| 对话编排 | `birdid/dialogue/engine.py` | 抽取→打分→重排→四种对话状态 | 编排入口，参数集中在构造器 |
| | `birdid/dialogue/reranker.py` | LLM 语义重排 + λ 融合 | `fuse()` 只在 top_k 内重分配质量 |
| | `birdid/dialogue/state.py` | 会话状态（可序列化） | `observed`/`asked`/`turn`/`history`/`season` |
| LLM | `birdid/llm/client.py` | OpenAI 兼容客户端 + `.env` 加载 | API 单次 15 秒超时，分阶段熔断与降级 |
| API | `birdid/api/main.py` | FastAPI 端点 + 静态挂载 | 全局单例 SPECIES/EXTRACTOR/RERANKER/STORE |
| | `birdid/api/schemas.py` | 请求/响应模型 | — |
| | `birdid/api/store.py` | SQLite 会话 | 版本检查、过期与容量回收 |
| 前端 | `web/index.html` `style.css` `app.js` | 侧边栏 + 识别/图鉴视图 | 原生 JS，无构建 |
| 数据管线 | `scripts/enrich/*` | CSV → 结构化知识库 | `build.py` 合并出 `species.json` |
| 知识库 | `birdid/knowledge/data/*.json` | 最终产物 `species.json`（208 种） | LLM 生成初稿，需人工复核 |
| 评测 | `birdid/eval/*` | 60 条用例 + 可选模型缓存 | `testset.json` 标注正确物种 |

**知识库数据契约**（`birdid/knowledge/data/species.json`，加载时经 `Species` 校验）：

- `id`：学名大写下划线，如 `PICA_SERICA`，是前端跳转图鉴的稳定键
- 关键字段：`name_cn/name_en/name_sci`、`group`（`wild` / `domestic_or_introduced`）、`nfga`（保护等级 I/II）、`iucn`、`residency`、`commonness`、`record_count`、`observed_seasons/observed_years`、`features`（`size/colors/part_colors/behavior/habitat/diet/voice/marks`）、`similar_species`、`confidence`
- `part_colors` 里可能存在 `bill/body/feet` 等非规范键，`Species` 的 `_normalize_parts` 会经 `ontology.PART_ALIASES` 归一到规范部位（`beak/belly/leg`…），改数据时不必强制统一原始键

**图鉴图片约定**：按 `id` 命名放入 `web/images/`（如 `PICA_SERICA.jpg`），缺失自动回退 `placeholder.svg`，补图零代码改动。

---

## 4. v0.4 的评测结果与口径

在 Python 3.12.3 和 Node 24.22.3 上复核。v0.3 的 57 个文件与归档逐字节一致，修改前 Python 测试 27/27 和 Node 模拟 DOM 测试通过。原始 30 条和新增 30 条样例未改动，知识库也未改动。

| 样本与停止规则 | Top-1 | Top-3 | 重排前 Recall@15 | MRR@5 | 平均总轮数 |
|---|---:|---:|---:|---:|---:|
| 原 30 条，首轮 | 10/30 | 17/30 | 28/30 | 0.458 | 1.00 |
| 原 30 条，首次首选命中 | 13/30 | 23/30 | 29/30 | 0.609 | 2.20 |
| 原 30 条，引擎自行停止 | 13/30 | 23/30 | 29/30 | 0.609 | 2.83 |
| 全 60 条，首轮 | 15/60 | 24/60 | 46/60 | 0.333 | 1.00 |
| 全 60 条，首次首选命中 | 21/60 | 36/60 | 56/60 | 0.480 | 2.33 |
| 全 60 条，引擎自行停止 | 21/60 | 36/60 | 56/60 | 0.480 | 2.75 |

以上均为离线、初始季节中性、按档案模拟回答。最终首选和前三命中数与 v0.3 离线基线相同。完整集的 3 条定论均正确，57 条保留候选，0 条无候选，覆盖率 5%。原 30 条为 2 条正确定论和 28 条待确认。样本都对应库内物种，新增 30 条是合成数据，尚需人工复核。此实验没有测量真实用户或在线 DeepSeek 的识别准确率。

**冬季对照。** 使用 `--offline --season 冬` 重跑同一批 60 条，首次首选命中即停为 20/60，自行停止为 19/60，最终前三 31/60，重排前 Recall@15 为 53/60。4 条定论中 1 条错误。样例“橙红色胸腹，尾巴红棕色，翅膀有白斑”标注北红尾鸲，最终麻雀排第一（73.31%），北红尾鸲排第三。请优先检查特征抽取、档案和先验，保留这条样例做回归。固定冬季用于敏感性分析，样例没有逐条核实观察日期。

- 默认 `--mode both` 只跑一次对话并从轨迹计算两种口径。单用 `--mode actual` 以引擎停止为准，正确标签只用于构造模拟回答与事后评分。`--mode first_hit` 复用旧式首次首选命中即停逻辑，仅供对照。平均轮数含首轮，分母为所有样例。可用 `--max-turns 6` 复现旧轮数上限，当前默认与应用一致为 10。
- `--legacy` 只选择前 30 条。`--season 冬` 设置初始季节，描述中的季节仍可覆盖。默认季节中性，实际应用默认按北京时间推算。
- `--report report.json` 保存版本、模型、参数、测试集哈希、降级次数和逐轮记录。Top-1/3、MRR@5 看返回的候选，未进前五的倒数名次计 0。Recall@15 统计真值是否进入融合前的前 15 名，无有效线索时不计命中。
- 覆盖率为定论数 / 全部。错误定论率为错误定论数 / 全部。定论准确率为正确定论数 / 定论数，无定论时记 null。总拒答率为（待确认 + 未知）/ 全部，另报仅未知占比。即使首选碰巧正确，待确认也不算给出定论。
- 配置有效密钥后，省略 `--offline` 可能产生模型费用。评测缓存按版本、服务地址、模型、提示词与输入区分，重排还包含有序候选档案。降级结果不写入模型缓存。含降级的运行应单独标注。CLI、评测和数据补全脚本不受 Web API 的调用预算约束。

## 5. 接口迁移和运行参数

`POST /chat` 保留原有候选、分数、问题，增加 `message` 和 `reason`。前端和命令行均用统一消息。此前判断 `phase == "result"` 的客户端需要同步更新。

| phase | 条件 | 客户端行为 |
|---|---|---|
| followup | 仍有值得询问的问题 | 展示 question。无特征时不展示先验候选 |
| identified | 有有效证据，首选 ≥ 0.70，领先第二名 ≥ 0.10，当前轮没有跳过 | 可展示识别结论 |
| uncertain | 有特征但证据不足，已停止追问 | 展示待确认候选和补充提示 |
| unknown | 停止时无有效证据或候选集为空 | 清除旧卡片，提示暂时无法识别 |

- `reason` 值为 need_evidence、threshold、skipped、turn_limit、no_question 或 no_candidates。连续两次明确跳过、到达第 10 轮或没有可区分的问题会停止追问。用户仍可补充信息。季节和时段本身不算有效外观或行为线索。分数是相对匹配程度，尚未校准。
- 会话仍存于 `BIRDID_DB`（默认 sessions.sqlite3），写入续期 24 小时，最多 5000 条。明文历史勿提交。旧状态没有 skips 时默认 0。先创建会话，失效返回 404，版本冲突返回 409。刷新网页不会自动恢复。容器持久化需挂载目录并设置数据库路径。
- 同源部署无需额外配置。分离部署在 app.js 前设置 window.THUWHATBIRD_API，服务端 BIRDID_ORIGINS 填逗号分隔的来源列表。反向代理需正确传递可信客户端 IP。
- 单条消息限 1–500 字符，空白或过长返回 422。HTTP 限额用 60 秒滑动窗口，超限返回 429 和 Retry-After，不写入对话。每种限额可以通过环境变量覆盖，0 表示不给该项配额。

| 环境变量 | 默认每分钟 | 范围 |
|---|---:|---|
| BIRDID_NEW_PER_MIN | 12 | 每 IP 创建会话 |
| BIRDID_CHAT_PER_MIN | 60 | 每 IP 聊天 |
| BIRDID_SESSION_PER_MIN | 15 | 每会话聊天 |
| BIRDID_MODEL_PER_MIN | 120 | 单进程共享的模型请求尝试，抽取和重排共用 |

- API 模型预算耗尽时回退规则抽取或确定性排序。每阶段最多请求一次，禁用 SDK 与 JSON 自动重试，最多生成 1024 tokens，单次超时 15 秒。两阶段串行，15 秒不是整轮时间保证。明确跳过不调用模型。限额约束请求量，不保证固定金额。多进程或多副本部署需在网关统一计数。
- 抽取与重排分别在连续 3 次失败后暂停 60 秒。冷却期后只放行一个恢复请求。预算耗尽不算服务故障。降级日志仅记录阶段、原因类别与耗时，不写用户原话、密钥或异常正文。

## 6. 本地验收与待办

- 46 项 Python 测试、Node 模拟 DOM 测试通过。包括跳过后恢复、并列候选、错误定论指标、模型超时与异常输出、熔断恢复、滑动窗口并发、预算共享、缓存隔离及 API 会话。
- 本机浏览器实测三条离线对话。无特征且连续跳过时清空结果。灰色、鸽子大小、在树上时显示待确认。灰蓝长尾加树林线索后识别灰喜鹊。
- 未调用付费模型，未验证 Docker。上线前单独评估在线效果、超时与成本，评估校内共享出口的限额。后续复核易混种和校园地名，补充真实模糊描述和库外样本，再比较候选召回与追问策略。继续保留词表校验、部位别名、稳定物种 ID、概率归一化与 .env 编码兼容。
