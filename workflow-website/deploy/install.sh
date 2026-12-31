#!/usr/bin/env bash
set -euo pipefail

# 在服务器上以 root 执行：bash deploy/install.sh /path/to/workflow-website
SRC="${1:-$(cd "$(dirname "$0")/.." && pwd)}"
APP_HOME=/opt/dugao
APP_DIR="$APP_HOME/app"
DATA_DIR="$APP_HOME/data"
BACKUP_DIR="$APP_HOME/backups"
SECRET_DIR="$APP_HOME/secrets"

if [[ ! -f "$SRC/backend/dugao/server.py" ]]; then
  echo "找不到后端文件，请把 workflow-website 源码目录作为参数传入。" >&2
  exit 2
fi

if ! command -v python3 >/dev/null; then
  echo "缺少 python3（需要 Python 3.11+）。" >&2
  exit 2
fi

if ! id dugao >/dev/null 2>&1; then
  useradd --system --home-dir "$APP_HOME" --shell /usr/sbin/nologin dugao
fi

mkdir -p "$APP_DIR" "$DATA_DIR" "$BACKUP_DIR" "$SECRET_DIR"
chmod 700 "$DATA_DIR" "$BACKUP_DIR" "$SECRET_DIR"

rm -rf "$APP_DIR/backend" "$APP_DIR/web" "$APP_DIR/skills"
cp -a "$SRC/backend" "$APP_DIR/"
cp -a "$SRC/web" "$APP_DIR/"
cp -a "$SRC/skills" "$APP_DIR/"
cp -a "$SRC/deploy" "$APP_DIR/"

if [[ ! -f "$APP_HOME/.env" ]]; then
  cp "$APP_DIR/deploy/dugao.env.example" "$APP_HOME/.env"
  chmod 600 "$APP_HOME/.env"
  echo "已生成 $APP_HOME/.env 模板；请修改管理员密码、网关地址、模型和密钥路径后重新运行本脚本。"
fi
chmod 600 "$APP_HOME/.env"

python3 -m compileall -q "$APP_DIR/backend"
chown -R dugao:dugao "$APP_HOME"

cp "$APP_DIR/deploy/dugao-workbench.service" /etc/systemd/system/dugao-workbench.service
systemctl daemon-reload
systemctl enable dugao-workbench
systemctl restart dugao-workbench

sleep 1
systemctl --no-pager --full status dugao-workbench | sed -n '1,12p'
echo "本机检查：curl -sS http://127.0.0.1:8840/healthz"
