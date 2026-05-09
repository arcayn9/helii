#!/usr/bin/env bash
set -e

on_error() {
  local code=$?
  echo ""
  echo "Something went wrong during installation."
  echo "Please read the error message above."
  echo ""
  read -r -p "Press Enter to close..."
  exit "$code"
}

trap on_error ERR

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

clear
echo "hélii Installer"
echo "====================="
echo ""
echo "Before continuing:"
echo "1. Install Cryptomator."
echo "2. Create and unlock your hélii vault in Cryptomator."
echo "3. Keep the unlocked vault path ready, for example: /Volumes/helii"
echo ""
read -r -p "Press Enter when your Cryptomator vault is unlocked..."
echo ""

find_python() {
  for candidate in python3.11 python3 python; do
    if command -v "$candidate" >/dev/null 2>&1; then
      if "$candidate" - <<'PY' >/dev/null 2>&1
import sys
raise SystemExit(0 if sys.version_info >= (3, 11) else 1)
PY
      then
        echo "$candidate"
        return 0
      fi
    fi
  done
  return 1
}

PYTHON_BIN="$(find_python || true)"
if [ -z "$PYTHON_BIN" ]; then
  echo "Python 3.11 or newer was not found."
  echo "Please install Python from https://www.python.org/downloads/ and run this installer again."
  echo ""
  read -r -p "Press Enter to close..."
  exit 1
fi

echo "Using Python: $("$PYTHON_BIN" --version)"
echo ""

venv_ok() {
  [ -x ".venv/bin/python" ] && ".venv/bin/python" - <<'PY' >/dev/null 2>&1
import sys
raise SystemExit(0 if sys.version_info >= (3, 11) else 1)
PY
}

if [ -d ".venv" ] && ! venv_ok; then
  echo "Existing .venv is not usable with Python 3.11 or newer. Recreating it..."
  rm -rf .venv
fi

if [ ! -d ".venv" ]; then
  echo "Creating the app's private Python environment..."
  "$PYTHON_BIN" -m venv .venv
else
  echo "Using existing .venv environment."
fi

echo "Installing app requirements..."
".venv/bin/python" -m pip install --upgrade pip
".venv/bin/python" -m pip install -r requirements.txt
echo ""

echo "Running first-time hélii setup..."
echo "When asked for the vault path, paste the unlocked Cryptomator path."
echo ""
".venv/bin/python" setup.py

trap - ERR

echo ""
echo "Installation complete."
echo "To start hélii later, double-click run-helii.command."
echo ""
read -r -p "Press Enter to close..."
