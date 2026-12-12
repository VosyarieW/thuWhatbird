# THUWhatBird 项目交接文档（供接力 Agent 使用）

> 本文档面向接手本项目的队友/Agent，说明「这是什么、怎么跑起来、代码在哪、现在什么状态、接下来该做什么」。
> 最后更新：2026-12-12，v0.3.0，基于本地 ab00a3a。已核对[清华 GitLab main](https://git.tsinghua.edu.cn/caoxy23/thuwhatbird/-/commit/64e2409e4a82a430cd13d62d78205cfd26988a15)，55 个文件路径一致，统一 CRLF/LF 后内容全部一致。未推送。。若与 `README.md` 冲突，以本文档的「现状」与「待办」章节为准（README 是产品说明，本文档是工程交接）。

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

# 5) 跑测试（27 项，包含 API）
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
| 领域核心（纯函数，无 IO/LLM） | `birdid/domain/bayes.py` | 先验×似然 → softmax 后验 | 所有概率在这里，可单测 |
| | `birdid/domain/ontology.py` | 受控词表 + 部位别名归一化 | 词表是匹配的「锚」 |
| | `birdid/domain/question.py` | 期望信息增益选下一问 | 按融合后候选概率估算答案分布 |
| | `birdid/domain/species.py` | 物种/特征 Pydantic 模型 + 词表校验 | 加载时归一化 part_colors |
| 特征抽取 | `birdid/extraction/llm_extractor.py` | LLM 结构化抽取，失败降级规则 | 温度 0.0，JSON 模式 |
| | `birdid/extraction/rules.py` | 纯规则离线兜底 | 关键词→词表映射 |
| 对话编排 | `birdid/dialogue/engine.py` | 抽取→打分→重排→决策 | 编排入口，参数集中在构造器 |
| | `birdid/dialogue/reranker.py` | LLM 语义重排 + λ 融合 | `fuse()` 只在 top_k 内重分配质量 |
| | `birdid/dialogue/state.py` | 会话状态（可序列化） | `observed`/`asked`/`turn`/`history`/`season` |
| LLM | `birdid/llm/client.py` | OpenAI 兼容客户端 + `.env` 加载 | 15 秒超时、SDK 重试一次 |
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

## 4. 当前状态与亮点

**已具备且质量较好（改动时勿破坏）：**

1. 职责边界清晰：概率计算全在 `domain/bayes.py`（无 IO/无 LLM），可复现、可单测，离线可用（无 key 自动降级规则引擎）。
2. 可解释性：候选概率和恒为 100%，每个候选附依据，输出保护等级/IUCN 徽标。
3. 主动追问基于信息增益，而非固定模板。
4. 词表归一化（`PART_ALIASES`）做得认真，把 LLM 输出的不一致部位键归一到规范集。
5. 评测基建完善：抽取/重排结果持久化缓存（`.extract_cache.json`/`.rerank_cache.json`），跨运行可复现，支持 A/B。

### 离线评测基线

Python 3.11，未调用外部模型。默认评测季节中性，描述中的季节仍生效。可加 `--season 冬`。单轮 MRR 只看返回的前五名。多轮为模拟用户最多六轮，首次首选命中即停止。

| 版本与样本 | 单轮首选 | 单轮前三 | MRR | 多轮首选 | 多轮前三 |
|---|---|---|---|---|---|
| 本地原版 30 条 | 10/30 | 17/30 | 0.453 | 13/30 | 20/30 |
| v0.3 原 30 条 | 10/30 | 17/30 | 0.458 | 13/30 | 23/30 |
| v0.3 全 60 条 | 15/60 | 24/60 | 0.333 | 21/60 | 36/60 |

旧文档记录的 53% / 87% 首轮结果未在本次离线复现。多轮末轮排名漏计已修正，差异不能全部归功于追问。新增 30 条为合成样例，待人工复核。未验证在线模型、真实浏览器与 Docker。

## 5. 本轮变更与验收

- #1 会话默认按 UTC+8 月份分季，支持“冬天”“7月”等覆盖。早晚时段不会清空季节。
- #2 前端消息走 textContent，候选及图鉴动态字段转义。Node 脚本使用模拟 DOM。
- #3 默认同源，分离部署时在 app.js 前设 window.THUWHATBIRD_API，后端 BIRDID_ORIGINS 填逗号分隔的完整来源。保留旧变量拼法。
- #4 未知、过期会话查询与聊天返回 404，并发写冲突返回 409。先 POST /session/new。
- #5 BIRDID_DB 默认当前目录 sessions.sqlite3。成功写入续期 24 小时，新建时清除过期数据并限制 5000 条。历史为本地明文，勿分发数据库。服务重启后凭原 ID 可续聊，网页刷新不自动恢复。Docker 需挂载持久目录并设置数据库路径。
- #9 按当前候选的特征分布选择体型、颜色、行为、环境。单个物种多个标签等权，缺失值按覆盖率处理。没有区分度时停止。
- 纠错支持“肚子不是白色，是黄色”“不是在树上，而是在水面”等常用句式。保留历史，重排从修正后重新积累原话。复杂否定和多个部位同时改色仍需人工核对。
- #12 新增 API、存储、季节、追问、纠错与前端回归。Python 包及 API 版本统一为 0.3.0。

## 6. 接力注意事项

保留 .env 的 BOM、UTF-16 兼容，勿提交密钥。保持词表校验、部位归一、稳定物种 ID 和 fuse 概率和为 1。改提示词或模型后核对缓存键，离线比较用 --offline。对外发布前先核对清华仓库最新提交，避免覆盖他人修改。

## 7. 下一步

1. #6、#7 在 llm/client.py 和 API 增加降级日志、熔断、限流，模拟超时验证其他会话可用。当前超时针对单次请求。
2. #11 复核新增样例、易混种和档案，分别报告原集和扩展集结果。
3. #8、#10 比较重排缓存及候选召回。记录延迟、调用次数及前三命中率。
4. #12 锁定依赖，增加 CI、浏览器端到端测试和容器健康检查。每次变更重跑第 2 节并更新第 4 节。
