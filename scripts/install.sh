#!/usr/bin/env bash
# Install or update the Allotrope Gomo6 bot on a Debian/Ubuntu server.
#
# Usage (as root from the bot source directory):
#   bash scripts/install.sh
#   bash scripts/install.sh --env-file /root/bot.env
#
# Existing /etc/allotrope-bot/bot.env is kept unless --env-file is passed.
set -Eeuo pipefail

APP_DIR="/opt/allotrope-bot"
ETC_DIR="/etc/allotrope-bot"
ENV_FILE="$ETC_DIR/bot.env"
SERVICE_NAME="allotrope-bot"
SERVICE_PATH="/etc/systemd/system/${SERVICE_NAME}.service"
BOT_USER="allotrope-bot"
SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_SRC=""

log()  { printf '  %s\n' "$*"; }
ok()   { printf '  \033[32mok\033[0m %s\n' "$*"; }
warn() { printf '  \033[33mwarn\033[0m %s\n' "$*"; }
die()  { printf '  \033[31merror\033[0m %s\n' "$*" >&2; exit 1; }

while [ "$#" -gt 0 ]; do
  case "$1" in
    --env-file)
      [ "$#" -ge 2 ] || die "--env-file requires a path"
      ENV_SRC="$2"
      shift 2
      ;;
    -h|--help)
      sed -n '2,11p' "$0" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    *)
      die "unknown argument: $1"
      ;;
  esac
done

[ "$(id -u)" -eq 0 ] || die "Run as root: sudo bash scripts/install.sh"

printf '\nAllotrope Gomo6 bot installer\n\n'

command -v python3 >/dev/null 2>&1 || die "python3 is required (apt-get install -y python3)"
python3 - <<'PY' || die "Python 3.10+ is required"
import sys
if sys.version_info < (3, 10):
    raise SystemExit(1)
PY
ok "Python $(python3 -c 'import sys; print(".".join(map(str, sys.version_info[:3])))')"

if [ -z "$ENV_SRC" ] && [ -f "$SRC_DIR/.env" ]; then
  ENV_SRC="$SRC_DIR/.env"
fi
if [ -n "$ENV_SRC" ]; then
  [ -f "$ENV_SRC" ] || die "env file not found: $ENV_SRC"
fi

if ! id -u "$BOT_USER" >/dev/null 2>&1; then
  useradd --system --no-create-home --home-dir /var/lib/allotrope-bot \
    --shell /usr/sbin/nologin "$BOT_USER"
  ok "Created system user $BOT_USER"
fi

if [ "$SRC_DIR" != "$APP_DIR" ]; then
  rm -rf "$APP_DIR"
  install -d -m 0755 "$APP_DIR"
  tar -C "$SRC_DIR" \
    --exclude='.git' --exclude='.git/*' \
    --exclude='__pycache__' --exclude='*.pyc' \
    --exclude='.env' --exclude='.venv' --exclude='venv' \
    --exclude='assets/*.svg' \
    -cf - . | tar -C "$APP_DIR" -xf -
else
  install -d -m 0755 "$APP_DIR"
fi
chown -R root:root "$APP_DIR"
ok "Installed bot code to $APP_DIR"

install -d -m 0700 "$ETC_DIR"
if [ -n "$ENV_SRC" ] && [ "$(readlink -f "$ENV_SRC")" != "$(readlink -f "$ENV_FILE" 2>/dev/null || true)" ]; then
  install -m 0600 -o root -g root "$ENV_SRC" "$ENV_FILE"
  ok "Installed configuration to $ENV_FILE (mode 600)"
fi
if [ ! -f "$ENV_FILE" ]; then
  install -m 0600 -o root -g root "$SRC_DIR/.env.example" "$ENV_FILE"
  warn "Created placeholder $ENV_FILE; fill in GOMO6_BOT_TOKEN and ALLOTROPE_API_TOKEN"
fi

install -m 0644 "$SRC_DIR/systemd/allotrope-bot.service" "$SERVICE_PATH"
systemctl daemon-reload
systemctl enable "$SERVICE_NAME.service" >/dev/null

if grep -q 'replace_me_' "$ENV_FILE"; then
  warn "Configuration still contains placeholders; service was enabled but not started."
  warn "Edit $ENV_FILE and run: systemctl restart $SERVICE_NAME"
  exit 0
fi

systemctl restart "$SERVICE_NAME.service"
sleep 2
if systemctl is-active --quiet "$SERVICE_NAME.service"; then
  ok "$SERVICE_NAME is active"
else
  warn "$SERVICE_NAME is not active; recent log:"
  journalctl -u "$SERVICE_NAME" -n 20 --no-pager || true
  exit 1
fi
log "Logs: journalctl -u $SERVICE_NAME -f"
log "Config: $ENV_FILE"
printf '\n'
