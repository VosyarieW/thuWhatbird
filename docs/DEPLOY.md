# THUWhatBird 上线部署指南（路线 A：香港服务器 + 域名 + Caddy 自动 HTTPS）

目标：把 THUWhatBird 部署到一台香港地域的轻量服务器，用自有域名 + 自动 HTTPS 对外提供服务，会话数据持久化，容器崩溃自动重启。

> 本文对应 ROADMAP v0.7 第①项「发布工程化」的第一步落地。上线前请逐项完成第 9 节的安全检查。

## 0. 准备清单

| 项 | 说明 |
|---|---|
| 服务器 | 香港地域轻量应用服务器（腾讯云/阿里云均可），2 核 2G 足够 |
| 域名 | 已购买，并已把 A 记录解析到服务器公网 IP（免 ICP 备案） |
| LLM key | DeepSeek（或兼容服务）API key |
| 软件 | 服务器上装好 Docker + Docker Compose v2 |

## 1. 购买服务器与域名

1. 轻量应用服务器选择**香港**地域（免 ICP 备案），系统选 Ubuntu 22.04 / Debian 12。
2. 购买域名（`.top` / `.xyz` 等一年二三十元）。
3. 域名控制台添加 DNS 记录：类型 `A`，主机记录 `@` 和 `www`，记录值为服务器公网 IP。
4. 安全组/防火墙放行端口：`22`（SSH）、`80`、`443`。

## 2. 服务器安装 Docker

SSH 登录服务器后执行（以 Ubuntu 为例）：

```bash
sudo apt-get update
sudo apt-get install -y docker.io docker-compose-v2
sudo systemctl enable --now docker
# 让当前用户免 sudo 用 docker（可选，执行后需重新登录）
sudo usermod -aG docker "$USER"
```

## 3. 拉取代码

二选一：

```bash
# A) git clone（私有仓库需要凭据，token 用完建议吊销）
git clone https://<用户名>:<AccessToken>@git.tsinghua.edu.cn/caoxy23/thuwhatbird.git
cd thuwhatbird
git checkout feature/v0.6.1-annual-report   # 或待合并后的 main

# B) 本地打包后上传（不想在服务器留凭据时用）
# 本机执行：
#   tar czf thuwhatbird.tgz --exclude=.git --exclude=.env .
# scp 上传到服务器后解压：
#   tar xzf thuwhatbird.tgz && cd thuwhatbird
```

## 4. 配置环境变量

```bash
cp .env.production.example .env
nano .env    # 至少填 BIRDID_DOMAIN 和 DEEPSEEK_API_KEY
```

## 5. 启动

```bash
docker compose up -d --build
docker compose ps          # birdid 应显示 (healthy)，caddy 应 Up
```

首次启动 Caddy 会自动向 Let's Encrypt 申请 HTTPS 证书（前提：80/443 已放行、域名已解析）。

## 6. 验证

```bash
curl https://你的域名/health
# 期望：{"status":"ok","llm_available":true,"species_count":208}
```

浏览器打开 `https://你的域名/`，测试「识别」对话和「年度报告」导入。

## 7. 日常运维

```bash
docker compose logs -f birdid      # 查看后端日志
docker compose up -d --build       # 更新代码后重建
docker compose down                # 停止（数据卷保留，勿加 -v 以免误删会话）

# 备份会话库（named volume 里的 SQLite）
docker run --rm -v thuwhatbird_birdid-data:/data -v "$PWD":/backup alpine \
  tar czf /backup/sessions-backup.tgz -C /data .
```

## 8. 回滚

```bash
git checkout <上一个可用提交>
docker compose up -d --build
# 如需回滚数据，用第 7 节的备份覆盖 birdid-data 卷
```

## 9. 上线前必查（安全）

- [ ] `.env` 未提交进 git（已 `.gitignore`），key 只存在于服务器
- [ ] 限流已按预期配置（建议先调保守，如 `BIRDID_MODEL_PER_MIN=20~30`）
- [ ] DeepSeek 后台设置了余额告警
- [ ] 年报导入走 HTTPS（Caddy 已自动提供）
- [ ] 反向代理已传真实客户端 IP（`--proxy-headers` 已配）
- [ ] 已确认访问人群范围，必要时加邀请口令，避免公开烧额度

## 10. 已知限制（v0.6.1）

- 会话库为**单实例 SQLite**，多副本部署需换共享存储，并在网关统一限流计数。
- `/chat` 会调用付费模型；限流约束的是请求量，不保证固定金额。
- Docker 生产环境此前尚未完整验收，本指南即为落地该验收的第一步；上线后请按 ROADMAP v0.7 补齐并发、熔断、恢复与回滚验证。
