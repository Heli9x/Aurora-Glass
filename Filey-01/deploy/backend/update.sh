#!/bin/bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
APP_SRC="$SCRIPT_DIR/app"
INSTALL_CONF="/etc/filey-backend/install.conf"
SERVICE="filey-backend.service"

if [[ $EUID -ne 0 ]]; then
    echo "Run this updater as root, for example: sudo ./update.sh" >&2
    exit 1
fi
INSTALL_DIR=""
SERVICE_USER=""
SERVICE_GROUP=""
if [[ -f "$INSTALL_CONF" ]]; then
    # shellcheck disable=SC1090
    source "$INSTALL_CONF"
fi
INSTALL_DIR="${FILEY_BACKEND_INSTALL_DIR:-${INSTALL_DIR:-/opt/filey-backend}}"
SERVICE_USER="${FILEY_BACKEND_SERVICE_USER:-${SERVICE_USER:-filey}}"
SERVICE_GROUP="${SERVICE_GROUP:-$(id -gn "$SERVICE_USER")}"
if [[ ! -f "$INSTALL_DIR/server.py" || ! -f "$APP_SRC/server.py" ]]; then
    echo "Backend release or existing installation is missing." >&2
    exit 1
fi

WAS_ACTIVE=0
if systemctl is-active --quiet "$SERVICE"; then
    WAS_ACTIVE=1
    systemctl stop "$SERVICE"
fi
BACKUP_DIR="${INSTALL_DIR}.bak-$(date +%Y%m%d%H%M%S)"
mkdir -p "$BACKUP_DIR"
for item in server.py backend requirements.txt; do
    [[ ! -e "$INSTALL_DIR/$item" ]] || cp -a "$INSTALL_DIR/$item" "$BACKUP_DIR/"
done
cp -a "$APP_SRC/." "$INSTALL_DIR/"
"$INSTALL_DIR/.venv/bin/pip" install --upgrade -r "$INSTALL_DIR/requirements.txt"
chown -R "$SERVICE_USER:$SERVICE_GROUP" "$INSTALL_DIR"

if [[ "$WAS_ACTIVE" == 1 ]]; then
    systemctl start "$SERVICE"
fi
echo ">> Backend updated; previous app backup: $BACKUP_DIR"
