# 渡稿私人工作台 · 部署说明

版本：0.1.0（2026-12-31 工程底座）

本目录是 `workflow-website` 独立分支上的可部署服务端。V6 原件 `supernova_workbench_v6.html` 保留为界面基线；生产页面为 `web/workbench.html`，由登录后的项目地址加载，并通过 `web/bridge.js` 接入服务端保存。

## 1. 当前已实现

- 账号密码登录、服务端 Session、HttpOnly Cookie、CSRF 校验、同源校验。
- 作品属主隔离；未登录不能访问项目、稿件、任务和管理接口。
- 服务端 SQLite 持久化：作品、V6 工作台状态、例文、稿件版本、检查点、任务、节点配置、审计日志。
- V6 页面自动保存、刷新恢复、手动版本快照、TXT 导出。
- 关键 V6 字段同步为稿件记录：导语、卡前架构、卡前正文、卡后正文、全稿。
- 服务端任务队列与重启中断标记；任务失败可手动重跑，不会把中断请求自动当成成功。
- 原版 `story-short-analyze` v3.3.0 执行器：保存原文、运行 `measure-short-metrics.js`、按 Stage 2–6 调用模型、写固定文件名、运行 `validate-short-output.js`，失败补修一次。
- 独立管理员后台 `/admin`：配置各节点模型、启用状态、正式提示词和模板；普通工作台不提供提示词查看、配置包导入导出。
- 零 Python 第三方依赖；运行原版拆文脚本需要服务器安装 Node.js。

## 2. 尚未接入，不能冒充完成

- 02 创意构思、03 导语、04 架构、05 卡前、06 卡后的 V6 按钮尚未全部映射到服务端节点；当前这些页面可编辑、保存、恢复和导出，内置模拟生成按钮在生产桥接层被拦截。
- 01 拆文执行器代码已接入，但未配置真实 Gemini/OpenAI 兼容网关时任务会明确失败；尚未进行真实长文联调。
- 云霎 V3.4.4 / Part2 / V3.2.5 工作流原件尚未接入；06 必须读取最后实际保存的卡前正文这一规则，将在节点级接入时以 `05_front` 最新保存版本为准。
- 尚未配置正式域名和受公共信任的 HTTPS 证书；当前可通过独立 IP 端口和 Caddy 内部证书访问。远程备份定时任务已安装。

## 3. 服务器要求

- Linux，Python 3.11+（当前使用标准库 `sqlite3`、`http.server`、`urllib`）。
- Node.js 18+，用于原版拆文度量和验收脚本。
- 应用本身仅监听 `127.0.0.1:8840`；公网访问通过独立 HTTPS 反代端口，不直接暴露应用 HTTP 端口。

## 4. 快速安装

```bash
# 将 workflow-website 目录上传到服务器，例如 /opt/dugao/src
sudo bash /opt/dugao/src/deploy/install.sh /opt/dugao/src
sudoedit /opt/dugao/.env
sudo systemctl restart dugao-workbench
curl -sS http://127.0.0.1:8840/healthz
```

`.env` 至少修改：

- `DUGAO_ADMIN_PASSWORD`：首次创建管理员；部署后建议从环境文件移除或改用密钥管理。
- `DUGAO_BASE_URL`：OpenAI 兼容网关根地址。
- `DUGAO_MODEL`：默认模型 ID；每个节点也可在 `/admin` 单独配置。
- `DUGAO_KEY_FILE`：模型密钥文件，权限 `600`，属主 `dugao`。

密钥不要发到聊天、不要写入前端、不要提交 Git。

## 5. 直接访问与 SSH 隧道

当前服务器使用独立 HTTPS 入口：

```text
https://服务器公网IP:18444/
```

没有域名时使用 Caddy 内部证书，浏览器会提示证书不受信任；确认是本人服务器后，在浏览器高级选项中继续即可。该入口由独立的 `dugao-public.service` 提供，只反代到 `127.0.0.1:8840`，不修改服务器上已有 Caddy、酒馆或其他站点配置。

防火墙需放行独立端口，例如：

```bash
ufw allow 18444/tcp
```

如云厂商还有安全组，也需要同步放行 `18444/tcp`。

也可以继续使用 SSH 隧道，不开放公网反代端口：

```powershell
ssh -N -L 8840:127.0.0.1:8840 用户名@服务器地址
```

浏览器打开 `http://127.0.0.1:8840/`。

## 6. 反向代理

使用 Nginx/Caddy 时启用 HTTPS，并把 `DUGAO_COOKIE_SECURE=true`。反代读取超时建议至少 600 秒，避免长正文生成被代理提前断开。

- 正式域名和公共证书示例：`deploy/Caddyfile.example`。
- 无域名、IP 独立端口和内部证书示例：`deploy/Caddyfile.public.example`。
- 独立 Caddy 系统服务示例：`deploy/dugao-public.service`。

## 7. 数据与备份

默认数据目录：`/opt/dugao/data`。

- `dugao.sqlite3`：账号、作品状态、稿件、版本、任务、节点配置和审计索引。
- `skill-runs/<job_id>/拆文库/`：原版 Skill 原文、报告、情节节点、写作手法和 `_meta.json`。

手动备份：

```bash
sudo -u dugao python3 /opt/dugao/app/deploy/backup.py \
  --data /opt/dugao/data --out /opt/dugao/backups
```

建议加入 root cron，例如每天 03:17：

```cron
17 3 * * * /usr/bin/sudo -u dugao /usr/bin/python3 /opt/dugao/app/deploy/backup.py >> /var/log/dugao-backup.log 2>&1
```

恢复演练：

1. 停止服务：`systemctl stop dugao-workbench`。
2. 将备份包解压到临时目录。
3. 用备份中的 `db/*.sqlite3` 覆盖 `/opt/dugao/data/dugao.sqlite3`。
4. 将 `files/`、`skill-runs/` 合并回 `/opt/dugao/data/`。
5. `chown -R dugao:dugao /opt/dugao/data`，启动服务并核对作品数、最新稿件和任务记录。

## 8. 本地测试

```powershell
$env:PYTHONPATH = (Get-Location).Path
python -m unittest discover -s tests -v
```

当前测试覆盖：未登录拦截、错误密码、登录与 CSRF、作品创建、V6 状态保存/恢复、字段同步、版本快照、TXT 导出、任务缺模型时失败、跨用户访问隔离。

## 9. 目录

```text
backend/dugao/       HTTP 服务、数据库、鉴权、任务队列、模型客户端、Skill 执行器
web/                 登录页、作品列表、V6 工作台、管理员后台、桥接脚本
skills/              原版 story-short-analyze v3.3.0
deploy/               systemd、安装、备份、反代和环境变量示例
tests/               自动化验收测试
docs/                验收记录与后续接入说明
```
