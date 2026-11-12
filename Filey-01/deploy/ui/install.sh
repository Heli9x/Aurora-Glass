#!/bin/bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
UI_SRC="$SCRIPT_DIR/ui"
source "$SCRIPT_DIR/install_helpers.sh"
INSTALL_DIR="${FILEY_UI_INSTALL_DIR:-/var/www/filey-ui}"

if [[ ! -d "$UI_SRC" ]]; then
    echo "Cannot find static UI files at $UI_SRC. Build and unpack the UI release first." >&2
    exit 1
fi
if ! command -v python3 >/dev/null; then
    echo "Python 3 is required to validate the backend API URL." >&2
    exit 1
fi

filey_prompt_url "Backend API URL (including /api)" api "${FILEY_API_BASE:-/api}"
API_BASE="$FILEY_PROMPT_RESULT"
mkdir -p "$INSTALL_DIR"
cp -a "$UI_SRC/." "$INSTALL_DIR/"
printf "window.FILEY_API_BASE = '%s';\n" "$API_BASE" > "$INSTALL_DIR/static/js/config.runtime.js"
echo ">> Static UI installed at $INSTALL_DIR"
echo ">> Backend API URL configured: $API_BASE"
echo ">> Configure your web server to serve this directory over HTTPS."
