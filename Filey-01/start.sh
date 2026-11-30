#!/bin/bash

set -euo pipefail

PROJECT_DIR="$(cd "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PYTHON="$PROJECT_DIR/.venv/bin/python3"
cd "$PROJECT_DIR"

case "${1:--aio}" in
    -h|--help)
        echo "Usage: ./start.sh [-aio|-ui|-s|-aurora|-aurora-split]"
        echo "  -aio          Run the combined application (default)."
        echo "  -ui           Preview the UI with temporary mock data; no real backend."
        echo "  -s            Run the UI and API as separate local processes."
        echo "  -aurora       Preview Aurora Hub with temporary mock data."
        echo "  -aurora-split Run Aurora Hub with a separate local API process."
        exit 0
        ;;
    -aio|-ui|-s|-aurora|-aurora-split) MODE="${1:--aio}" ;;
    *) echo "Unknown option: $1. Use --help for usage." >&2; exit 2 ;;
esac
if [[ $# -gt 1 ]]; then
    echo "Expected at most one option. Use --help for usage." >&2
    exit 2
fi

if [[ "$MODE" == "-ui" ]]; then
    exec python3 "$PROJECT_DIR/dev_server.py" ui
fi
if [[ "$MODE" == "-aurora" ]]; then
    exec python3 "$PROJECT_DIR/dev_server.py" aurora
fi
if [[ ! -x "$PYTHON" ]]; then
	echo "Missing virtual environment: $PROJECT_DIR/.venv" >&2
	exit 1
fi
if [[ "$MODE" == "-s" ]]; then
    exec "$PYTHON" "$PROJECT_DIR/dev_server.py" split
fi
if [[ "$MODE" == "-aurora-split" ]]; then
    exec "$PYTHON" "$PROJECT_DIR/dev_server.py" aurora-split
fi
exec "$PYTHON" "$PROJECT_DIR/server.py"
