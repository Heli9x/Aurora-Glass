#!/bin/bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
UI_SRC="$SCRIPT_DIR/ui"
INSTALL_DIR="${FILEY_UI_INSTALL_DIR:-/var/www/filey-ui}"

if [[ ! -f "$INSTALL_DIR/index.html" ]]; then
    echo "No installed Filey UI found at $INSTALL_DIR; use install.sh first." >&2
    exit 1
fi
if [[ ! -d "$UI_SRC" ]]; then
    echo "Cannot find updated UI files at $UI_SRC." >&2
    exit 1
fi

BACKUP_DIR="${INSTALL_DIR}.bak-$(date +%Y%m%d%H%M%S)"
cp -a "$INSTALL_DIR" "$BACKUP_DIR"
cp -a "$UI_SRC/." "$INSTALL_DIR/"
if [[ -f "$BACKUP_DIR/static/js/config.runtime.js" ]]; then
    cp "$BACKUP_DIR/static/js/config.runtime.js" "$INSTALL_DIR/static/js/config.runtime.js"
fi
echo ">> UI updated at $INSTALL_DIR"
echo ">> Previous UI backup: $BACKUP_DIR"
