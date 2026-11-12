#!/bin/bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
APP_SRC="$SCRIPT_DIR/app"
source "$SCRIPT_DIR/install_helpers.sh"
INSTALL_DIR="${FILEY_BACKEND_INSTALL_DIR:-/opt/filey-backend}"
SERVICE_USER="${FILEY_BACKEND_SERVICE_USER:-${SUDO_USER:-filey}}"
STORAGE_DIR="${FILEY_STORAGE_DIR:-/run/media/$SERVICE_USER/FS-STORAGE}"
PORT="${FILEY_PORT:-9101}"
INSTALL_CONF="/etc/filey-backend/install.conf"

if [[ $EUID -ne 0 ]]; then
    echo "Run this installer as root, for example: sudo ./install.sh" >&2
    exit 1
fi
if [[ ! -f "$APP_SRC/server.py" || ! -d "$APP_SRC/backend" ]]; then
    echo "Cannot find the backend release files at $APP_SRC." >&2
    exit 1
fi
if ! id "$SERVICE_USER" &>/dev/null; then
    useradd --system --create-home --shell /usr/sbin/nologin "$SERVICE_USER"
fi
SERVICE_GROUP="$(id -gn "$SERVICE_USER")"
if [[ ! "$INSTALL_DIR" =~ ^/[A-Za-z0-9._/-]+$ ]]; then
    echo "Installation path must be absolute and contain only letters, digits, dot, underscore, slash or hyphen." >&2
    exit 1
fi

apt-get update -y
apt-get install -y python3 python3-venv python3-pip ffmpeg

filey_prompt_url "HTTPS origin hosting the Filey UI" origin "${FILEY_CORS_ORIGINS:-}"
UI_ORIGIN="$FILEY_PROMPT_RESULT"

if [[ ! -d "$STORAGE_DIR" ]]; then
    mkdir -p "$STORAGE_DIR"
    chown "$SERVICE_USER:$SERVICE_GROUP" "$STORAGE_DIR"
fi
mkdir -p "$INSTALL_DIR" /etc/filey-backend
cp -a "$APP_SRC/." "$INSTALL_DIR/"
python3 -m venv "$INSTALL_DIR/.venv"
"$INSTALL_DIR/.venv/bin/pip" install --upgrade pip
"$INSTALL_DIR/.venv/bin/pip" install -r "$INSTALL_DIR/requirements.txt"
chown -R "$SERVICE_USER:$SERVICE_GROUP" "$INSTALL_DIR"

filey_setup_admin "$INSTALL_DIR" "$STORAGE_DIR" "$SERVICE_USER"

cat > /etc/filey-backend/filey-backend.env <<EOF
FILEY_API_ONLY=1
FILEY_CROSS_ORIGIN=1
FILEY_COOKIE_SECURE=1
FILEY_HOST=127.0.0.1
FILEY_TRUST_PROXY=1
FILEY_PORT=$PORT
FILEY_STORAGE_DIR=$STORAGE_DIR
FILEY_CORS_ORIGINS=$UI_ORIGIN
EOF
chmod 640 /etc/filey-backend/filey-backend.env
chown root:"$SERVICE_GROUP" /etc/filey-backend/filey-backend.env
cat > "$INSTALL_CONF" <<EOF
INSTALL_DIR=$INSTALL_DIR
SERVICE_USER=$SERVICE_USER
SERVICE_GROUP=$SERVICE_GROUP
EOF
chmod 640 "$INSTALL_CONF"
chown root:"$SERVICE_GROUP" "$INSTALL_CONF"

cat > /etc/systemd/system/filey-backend.service <<EOF
[Unit]
Description=Filey API backend
After=network.target

[Service]
Type=simple
User=$SERVICE_USER
Group=$SERVICE_GROUP
WorkingDirectory=$INSTALL_DIR
EnvironmentFile=/etc/filey-backend/filey-backend.env
ExecStart=$INSTALL_DIR/.venv/bin/python3 $INSTALL_DIR/server.py
Restart=on-failure
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload

echo ">> Backend installed at $INSTALL_DIR; storage is $STORAGE_DIR."
echo ">> UI origin configured: $UI_ORIGIN"
echo ">> Before starting, stop any combined service using the same storage, then run:"
echo ">>   systemctl enable --now filey-backend.service"
echo ">> The existing combined Filey service was not changed or stopped."
