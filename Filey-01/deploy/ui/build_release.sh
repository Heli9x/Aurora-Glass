#!/bin/bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
RELEASE_DIR="$PROJECT_DIR/release"
STAGE_DIR="$(mktemp -d)"
ARCHIVE="$RELEASE_DIR/filey-ui-release.zip"
trap 'rm -rf "$STAGE_DIR"' EXIT

mkdir -p "$STAGE_DIR/ui" "$RELEASE_DIR"
cp -a "$PROJECT_DIR/frontend/index.html" "$PROJECT_DIR/frontend/static" "$PROJECT_DIR/frontend/aurora" "$STAGE_DIR/ui/"
cp "$PROJECT_DIR/deploy/ui/install.sh" "$PROJECT_DIR/deploy/ui/update.sh" "$STAGE_DIR/"
cp "$PROJECT_DIR/deploy/common/install_helpers.sh" "$STAGE_DIR/"
cp "$PROJECT_DIR/dev/SPLIT_DEPLOYMENT.md" "$STAGE_DIR/README-SPLIT.md"
(
    cd "$STAGE_DIR"
    zip -r -q "$STAGE_DIR/release.zip" install.sh update.sh install_helpers.sh README-SPLIT.md ui
)
mv -f "$STAGE_DIR/release.zip" "$ARCHIVE"
echo ">> Created $ARCHIVE"
