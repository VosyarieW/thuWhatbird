# THUWhatBird 项目交接文档（供接力 Agent 使用）

> 本文档面向接手本项目的队友/Agent，说明「这是什么、怎么跑起来、代码在哪、现在什么状态、接下来该做什么」。
> 最后更新：最近一次整理。若与 `README.md` 冲突，以本文档的「现状」与「待办」章节为准（README 是产品说明，本文档是工程交接）。

---

## 1. 项目是什么

一个**基于对话的清华校园鸟类识别智能体**。用户用自然语言描述看到的鸟，系统结合 208 种校园鸟类知识库，给出**带概率的候选物种**，并通过**主动追问**逐步缩小范围，直到置信度达标给出结论。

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

# 5) 跑测试（当前 22 个，只覆盖 domain/dialogue，API 与前端无测试）
python -m pytest birdid/tests/ -v

# 6) 跑评测（30 条用例；抽取/重排结果有缓存，跨运行可复现）
python birdid/eval/evaluate.py
```

> 注意：`llm/client.py` 自己实现了一个极简 `.env` 解析器（`_load_env`），会处理 UTF-8/BOM 与 UTF-16（PowerShell 默认），**不要**随意换成 `python-dotenv` 而不检查该行为。

---

## 3. 架构与目录

```
用户输入 → [特征抽取] → [贝叶斯打分] → [LLM 重排序] → [决策: 结论 or 信息增益追问]
```

| 层 | 模块 | 职责 | 关键点 |
|---|---|---|---|
| 领域核心（纯函数，无 IO/LLM） | `birdid/domain/bayes.py` | 先验×似然 → softmax 后验 | 所有概率在这里，可单测 |
| | `birdid/domain/ontology.py` | 受控词表 + 部位别名归一化 | 词表是匹配的「锚」 |
| | `birdid/domain/question.py` | 期望信息增益选下一问 | 熵估计用均匀先验（见待办#9） |
| | `birdid/domain/species.py` | 物种/特征 Pydantic 模型 + 词表校验 | 加载时归一化 part_colors |
| 特征抽取 | `birdid/extraction/llm_extractor.py` | LLM 结构化抽取，失败降级规则 | 温度 0.0，JSON 模式 |
| | `birdid/extraction/rules.py` | 纯规则离线兜底 | 关键词→词表映射 |
| 对话编排 | `birdid/dialogue/engine.py` | 抽取→打分→重排→决策 | 编排入口，参数集中在构造器 |
| | `birdid/dialogue/reranker.py` | LLM 语义重排 + λ 融合 | `fuse()` 只在 top_k 内重分配质量 |
| | `birdid/dialogue/state.py` | 会话状态（可序列化） | `observed`/`asked`/`turn`/`history`/`season` |
| LLM | `birdid/llm/client.py` | OpenAI 兼容客户端 + `.env` 加载 | 缺 timeout（见待办#6） |
| API | `birdid/api/main.py` | FastAPI 端点 + 静态挂载 | 全局单例 SPECIES/EXTRACTOR/RERANKER/STORE |
| | `birdid/api/schemas.py` | 请求/响应模型 | — |
| | `birdid/api/store.py` | 内存会话存储（线程安全） | 无 TTL、重启丢失（见待办#5） |
| 前端 | `web/index.html` `style.css` `app.js` | 侧边栏 + 识别/图鉴视图 | 原生 JS，无构建 |
| 数据管线 | `scripts/enrich/*` | CSV → 结构化知识库 | `build.py` 合并出 `species.json` |
| 知识库 | `birdid/knowledge/data/*.json` | 最终产物 `species.json`（208 种） | LLM 生成初稿，需人工复核 |
| 评测 | `birdid/eval/*` | 30 条用例 + 缓存 | `testset.json` 标注正确物种 |

**知识库数据契约**（`birdid/knowledge/data/species.json`，加载时经 `Species` 校验）：

- `id`：学名大写下划线，如 `PICA_SERICA`，是前端跳转图鉴的稳定键
- 关键字段：`name_cn/name_en/name_sci`、`group`（`wild` / `domestic_or_introduced`）、`nfga`（保护等级 I/II）、`iucn`、`residency`、`commonness`、`record_count`、`observed_seasons/observed_years`、`features`（`size/colors/part_colors/behavior/habitat/diet/voice/marks`）、`similar_species`、`confidence`
- `part_colors` 里可能存在 `bill/body/feet` 等非规范键，`Species` 的 `_normalize_parts` 会经 `ontology.PART_ALIASES` 归一到规范部位（`beak/belly/leg`…），改数据时不必强制统一原始键

**图鉴图片约定**：按 `id` 命名放入 `web/images/`（如 `PICA_SERICA.jpg`），缺失自动回退 `placeholder.svg`，补图零代码改动。

---

## 4. 当前状态与亮点

**已具备且质量较好（改动时勿破坏）：**

1. 职责边界清晰：概率计算全在 `domain/bayes.py`（无 IO/无 LLM），可复现、可单测，离线可用（无 key 自动降级规则引擎）。
2. 可解释性：候选概率和恒为 100%，每个候选附依据，输出保护等级/IUCN 徽标。
3. 主动追问基于信息增益，而非固定模板。
4. 词表归一化（`PART_ALIASES`）做得认真，把 LLM 输出的不一致部位键归一到规范集。
5. 评测基建完善：抽取/重排结果持久化缓存（`.extract_cache.json`/`.rerank_cache.json`），跨运行可复现，支持 A/B。

**当前评测基线**（README，30 条用例）：单轮 top-1 53% / top-3 87% / MRR 0.684；多轮追问收敛 top-1 67% / top-3 87%。

---

## 5. 待办清单（按优先级，建议按此顺序接力）

> 每项都给了「问题定位 → 改法 → 验收标准」。改动后请跑 `pytest` 与 `evaluate.py` 确认无回归。

### 🔴 P0 —— 正确性与安全（先做）

#### #1 季节先验是「死代码」，导致候鸟反季不区分
- **定位**：`birdid/dialogue/engine.py:107-108`，`set_season` 只在出现 time 时被设为 `None`；全项目无任何地方按真实日期推导季节。`bayes.py` 的 `_season_factor` 只有单测在跑。
- **改法**：在会话创建/`Engine` 初始化时按 `datetime.now().month` 推导季节（3-5 春、6-8 夏、9-11 秋、12-2 冬），允许用户描述覆盖。
- **验收**：冬天问"看到一只大天鹅/候鸟"，冬候鸟与夏候鸟的先验应出现明显差异；补一个断言季节推导的单测。

#### #2 前端 XSS
- **定位**：`web/app.js` 多处 `innerHTML` 拼接**用户输入**（`appendMessage("user", text)`）与 **LLM 输出**（reasons/question），LLM 输出可被 prompt 注入诱导。
- **改法**：用户文本走 `textContent`；结构化内容用 `DOM` API 或统一 `escapeHtml()`；`data-id` 等属性值同样转义。
- **验收**：输入 `<img src=x onerror=alert(1)>` 不会执行，只作为纯文本显示。

#### #3 CORS 配置非法
- **定位**：`birdid/api/main.py:73-79`，`allow_origins=["*"]` 与 `allow_credentials=True` 组合是浏览器禁止的。
- **改法**：改为显式白名单，或去掉 `allow_credentials`。
- **验收**：生产配置下同域请求正常，跨域白名单外被拒。

#### #4 `get_session` 返回不一致的 session_id
- **定位**：`birdid/api/main.py:88-96`，会话不存在时 `STORE.create()` 建了新会话取数据，响应却返回旧的（无效）`session_id`。
- **改法**：不存在时返回 404，或返回新建会话的真实 id。
- **验收**：用不存在 id 请求 `/session/{id}` 行为符合预期，写 API 测试覆盖。

### 🟡 P1 —— 健壮性与可运维

#### #5 内存会话存储无法横向扩展
- **定位**：`birdid/api/store.py`，纯内存 dict，重启丢失、无 TTL、多实例不共享。
- **改法**：短期加 TTL/定期清理 + 容量上限；中期换 Redis 或 SQLite/文件持久化。
- **验收**：废弃会话可被回收；重启后策略明确（丢失 or 持久化）并有测试。

#### #6 LLM 调用缺超时、缺熔断、异常静默
- **定位**：`birdid/llm/client.py` 创建 OpenAI 客户端未传 `timeout`；`reranker.rerank`、`llm_extractor.extract` 的 `except Exception` 静默吞掉。
- **改法**：加 `timeout=`（如 15s）、`max_retries`；失败降级时记日志（含耗时）；加简单熔断，连续失败短暂走规则引擎。
- **验收**：模拟 LLM 超时/报错，请求能按超时返回、有日志可查、不影响其他会话。

#### #7 无鉴权与限流
- **定位**：`birdid/api/main.py`，`/chat` 每轮触发 1~2 次付费 LLM 调用，无鉴权/限流。
- **改法**：加按 IP/session 限流与可选鉴权；生产放网关层。
- **验收**：压测下单会话不会无限触发 LLM 调用。

### 🟢 P2 —— 性能与算法

#### #8 每轮串行两次 LLM 调用
- **定位**：每轮 = 1 次抽取 + 1 次重排，串行阻塞；追问轮对相似候选重复重排。
- **改法**：重排结果按「observation + 候选序」短时缓存；抽取与重排可异步；候选分布稳定时降低重排频率。
- **验收**：`evaluate.py` 结果不劣化，单轮 LLM 调用次数/延迟下降。

#### #9 信息增益估算用均匀先验
- **定位**：`birdid/domain/question.py:41-44`，枚举所有答案**等权平均**期望熵。
- **改法**：用当前后验分布下各答案的边际概率加权，或对最可能答案抽样估计。
- **验收**：追问选择与基线对比，多轮收敛成功率不下降（可看 `evaluate.py`）。

#### #10 `fuse` 无法「救回」top_k 之外的正确答案
- **定位**：`birdid/dialogue/reranker.py` 的 `fuse()` 只在 `top_k`（默认 15）子集内重分配质量。
- **改法**：实验增大 `top_k`，或给 LLM 一个「其他/都不对」兜底项以支持子集外召回。
- **验收**：单轮 top-1/top-3 相对 53%/87% 基线有提升或持平。

### 🔵 P3 —— 数据质量

#### #11 知识库是 LLM 初稿，多个字段未利用
- **定位**：`Species.confidence`、`similar_species`（全空）、`observed_years`、`record_count` 在打分里均未使用。
- **改法**：
  - 优先人工复核保护级、易混种（如麻雀/树麻雀、乌鸫/紫啸鸫）档案；
  - `confidence` 融入先验（低置信降权）；
  - 用 `similar_species` 生成针对性追问（"是 XX 还是 YY？"）；
  - `observed_years` 做时间衰减。
- **验收**：易混种用例（可加到 `eval/testset.json`）的区分度提升。

### ⚙️ P4 —— 工程质量

#### #12 依赖未锁、无打包元数据、测试覆盖不均衡
- **定位**：`requirements.txt` 全 `>=`；无 `pyproject.toml`；22 个测试只覆盖 domain/dialogue；`Dockerfile` 单阶段、非 root、无 healthcheck。
- **改法**：锁依赖；加 API 端点测试；Dockerfile 加 `HEALTHCHECK` 与非 root 用户。
- **验收**：CI 可一键安装/测试/构建；`/health`、`/chat`、`/session/*`、`/species` 均有测试。

---

## 6. 改代码时的注意事项（坑）

1. **`.env` 解析是自研的**（处理 UTF-16），替换前先理解 `llm/client.py:_load_env`。
2. **数据加载会做词表归一化**：改 `species.json` 时，`colors/behavior/habitat` 会被 `Species` 校验器过滤掉词表外的值，`part_colors` 会被归一化；**不要**在 `species.json` 里写词表外的值然后指望打分用得到。
3. **季节字段与 time（时段）是两码事**：`observed["time"]` 是「早晨/中午/傍晚/夜间」且当前在打分里被显式忽略（`bayes.py:167-169`）；「季节」是 `state.season`，目前是死代码（见 #1）。
4. **`fuse()` 保持概率和为 1**：任何重排改动都要保证归一化不破坏（有单测 `test_reranker.py`）。
5. **评测有缓存**：改了抽取 prompt 或重排 prompt 后，缓存 key 会变化自动失效；但若改动不影响 key 而想强制重跑，删掉 `birdid/eval/.extract_cache.json` 与 `.rerank_cache.json`。
6. **静态前端同域托管**：`api/main.py` 在最后 mount `web/`，API 路由优先；前端 `API_BASE` 默认硬编码 `http://localhost:8000`（`web/app.js:2`），生产同域部署时需改为空串/同源。

---

## 7. 建议的接力顺序（一句话路线图）

```
P0: #1 季节推导 → #2 XSS → #4 get_session bug → #3 CORS
P1: #6 LLM 超时+日志 → #5 会话 TTL/持久化 → #7 限流
P2: #10 fuse 召回 / #8 重排缓存 → #9 信息增益加权
P3: #11 易混种数据复核
P4: #12 锁依赖 + API 测试 + CI
```

每完成一项：跑 `pytest` + `evaluate.py`，把基线数字更新进本文档第 4 节。
