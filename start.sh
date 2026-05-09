#!/usr/bin/env bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

PYTHON_BIN="python3"

if [ -x ".venv/bin/python" ]; then
  PYTHON_BIN=".venv/bin/python"
fi

# Read port from config.json (default 8000)
PORT=$("$PYTHON_BIN" -c "import json; cfg=json.load(open('config.json')); print(cfg.get('app_port', 8000))" 2>/dev/null || echo 8000)

echo "Starting hélii on http://localhost:$PORT"
echo "Press Ctrl+C to stop."
echo ""

"$PYTHON_BIN" -m uvicorn main:app --host 127.0.0.1 --port "$PORT" --reload
