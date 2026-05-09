#!/usr/bin/env bash
set -e

on_error() {
  local code=$?
  echo ""
  echo "hélii could not start."
  echo "Please read the error message above."
  echo ""
  read -r -p "Press Enter to close..."
  exit "$code"
}

trap on_error ERR

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

clear
echo "Starting hélii"
echo "================"
echo ""

if [ ! -x ".venv/bin/python" ]; then
  echo "The app has not been installed yet."
  echo "Please double-click install.command first."
  echo ""
  read -r -p "Press Enter to close..."
  exit 1
fi

if [ ! -f "config.json" ]; then
  echo "config.json was not found."
  echo "Please double-click install.command first."
  echo ""
  read -r -p "Press Enter to close..."
  exit 1
fi

PORT=$(".venv/bin/python" - <<'PY'
import json
try:
    with open("config.json") as f:
        cfg = json.load(f)
    print(cfg.get("app_port", 8000))
except Exception:
    print(8000)
PY
)

URL="http://localhost:${PORT}"

echo "Make sure your Cryptomator vault is unlocked."
echo "Opening ${URL}"
echo ""
echo "Leave this window open while using the journal."
echo "Close this window when you are done."
echo ""

if command -v open >/dev/null 2>&1; then
  (sleep 2; open "$URL") &
fi

set +e
".venv/bin/python" -m uvicorn main:app --host 127.0.0.1 --port "$PORT"
status=$?
set -e
trap - ERR

echo ""
if [ "$status" -eq 0 ]; then
  echo "hélii has stopped."
else
  echo "hélii stopped with an error."
fi
echo ""
read -r -p "Press Enter to close..."
exit "$status"
