# THUWhatBird · Railway 部署指南

> 目标：把项目部署到 [Railway](https://railway.com)，获得 `xxx.up.railway.app` 形式的 HTTPS 域名，免服务器、免域名、免备案。本项目是 FastAPI 长驻服务 + SQLite 会话，Railway 支持 Dockerfile 和持久卷，可以承载。

## 0. 我（Agent）做不了、需要你本人完成的两件事

1. **登录**：`railway login` 走浏览器 OAuth，绑定的是你的账号。
2. **支付方式**：Railway 已无永久免费档（新账号有少量试用额度），部署前需在控制台绑定支付方式。

其余（项目改造、配置、命令清单）都已准备好，见下文。

## 1. 已为 Railway 做的项目改造

| 文件 | 改动 |
|---|---|
| `Dockerfile` | 改为监听 `$PORT`（Railway 注入，本地回退 8000），并信任反代的 `X-Forwarded-For`（按 IP 限流需要） |
| `railway.toml` | 指定 `DOCKERFILE` 构建 + `/health` 健康检查 + 失败重启策略 |

## 2. 在你自己的终端安装 Railway CLI

任选其一（Windows）：

```bash
# 方式 A：用 Git Bash / WSL 跑官方一键脚本
curl -fsSL agents.railway.com | sh

# 方式 B：npm（需先装 Node）
npm i -g @railway/cli

# 方式 C：scoop
scoop install railway
```

安装后登录：

```bash
railway login     # 弹出浏览器完成授权
railway whoami    # 确认登录身份
```

## 3. 部署步骤（在项目根目录 D:\THUWhatBird 执行）

```bash
# 1) 关联/创建项目（首次会让你选团队、填项目名，如 thuwhatbird）
railway init

# 2) 部署（Railway 会用 railway.toml + Dockerfile 构建）
railway up

# 3) 生成公开 HTTPS 域名
railway domain

# 4) 挂持久卷存 SQLite 会话（挂载点 /data，重启不丢会话）
railway volume add -m /data

# 5) 配置环境变量（key 用真实值替换）
railway variables set DEEPSEEK_API_KEY=sk-xxxx
railway variables set DEEPSEEK_BASE_URL=https://llmapi.paratera.com/v1
railway variables set DEEPSEEK_MODEL=DeepSeek-V4-Flash
railway variables set BIRDID_DB=/data/sessions.sqlite3
railway variables set BIRDID_MODEL_PER_MIN=30

# 6) 变更环境变量/挂卷后会触发重新部署，等待并查看状态
railway status
railway logs
```

> 说明：`railway variables set` 与 `railway volume add` 之后通常会自动触发一次重新部署；若没有，再执行一次 `railway up`。

## 4. 环境变量清单

| 变量 | 必填 | 默认 | 说明 |
|---|---|---|---|
| `DEEPSEEK_API_KEY` | ✅ | — | LLM key，缺失会退化为离线规则模式 |
| `DEEPSEEK_BASE_URL` | 否 | `https://api.deepseek.com` | 兼容服务的地址 |
| `DEEPSEEK_MODEL` | 否 | `deepseek-chat` | 模型名 |
| `BIRDID_DB` | ✅（建议） | `sessions.sqlite3` | **必须指向卷**：`/data/sessions.sqlite3` |
| `BIRDID_NEW_PER_MIN` | 否 | 12 | 每 IP 每分钟新建会话数 |
| `BIRDID_CHAT_PER_MIN` | 否 | 60 | 每 IP 每分钟聊天数 |
| `BIRDID_SESSION_PER_MIN` | 否 | 15 | 每会话每分钟聊天数 |
| `BIRDID_MODEL_PER_MIN` | 否 | 120 | 单进程共享的模型请求尝试数 |

⚠️ `/chat` 会调用付费模型，公开后任何人可烧额度。上线前把 `BIRDID_MODEL_PER_MIN` 调保守（如 20~30），并在 DeepSeek 后台设余额告警。

## 5. 验证

```bash
curl https://你的域名.up.railway.app/health
# 期望：{"status":"ok","llm_available":true,"species_count":208}
```

浏览器打开 `https://你的域名.up.railway.app/`，测试「识别」对话与「年度报告」导入。

## 6. 已知限制与注意

- **冷启动**：Railway 免费/低档在闲置一段时间后会暂停，首个请求需等待冷启动（数十秒）。若要求低延迟，需付费档或改用香港服务器路线。
- **单副本**：挂持久卷后副本数钉为 1，不要设置多副本。
- **限流口径**：`BIRDID_MODEL_PER_MIN` 是单进程内计数；多副本部署需在网关统一计数（本项目当前单副本，无此问题）。
- **年报导入**：需 HTTPS（Railway 已自带），且后端只做内存解析、不落盘，符合「不记录请求体」要求。

## 7. 上线前检查

- [ ] `DEEPSEEK_API_KEY` 只存在 Railway 变量里，未提交进 git
- [ ] 限流已调保守，DeepSeek 已设余额告警
- [ ] `/health` 返回 200、`species_count=208`
- [ ] 挂载的 `/data` 卷已就位，`BIRDID_DB` 指向卷内
