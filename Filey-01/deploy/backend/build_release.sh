#!/bin/bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
RELEASE_DIR="$PROJECT_DIR/release"
STAGE_DIR="$(mktemp -d)"
ARCHIVE="$RELEASE_DIR/filey-backend-release.zip"
trap 'rm -rf "$STAGE_DIR"' EXIT

mkdir -p "$STAGE_DIR/app" "$RELEASE_DIR"
cp -a "$PROJECT_DIR/server.py" "$PROJECT_DIR/backend" "$PROJECT_DIR/requirements.txt" "$STAGE_DIR/app/"
find "$STAGE_DIR/app" -type d -name __pycache__ -prune -exec rm -rf {} +
find "$STAGE_DIR/app" -type f \( -name '*.pyc' -o -name '*.pyo' \) -delete
cp "$PROJECT_DIR/deploy/backend/install.sh" "$PROJECT_DIR/deploy/backend/update.sh" "$STAGE_DIR/"
cp "$PROJECT_DIR/deploy/common/install_helpers.sh" "$STAGE_DIR/"
cp "$PROJECT_DIR/dev/SPLIT_DEPLOYMENT.md" "$STAGE_DIR/README-SPLIT.md"
(
    cd "$STAGE_DIR"
    zip -r -q "$STAGE_DIR/release.zip" install.sh update.sh install_helpers.sh README-SPLIT.md app
)
mv -f "$STAGE_DIR/release.zip" "$ARCHIVE"
echo ">> Created $ARCHIVE"
