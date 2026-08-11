#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"

PYTHON="python3"

if ! command -v "$PYTHON" >/dev/null 2>&1; then
  echo "ERROR: python3 is not installed or not available in PATH."
  echo "Install Python 3 from https://www.python.org/downloads/"
  exit 1
fi

if [ ! -d ".venv" ]; then
  echo "Creating virtual environment..."
  "$PYTHON" -m venv .venv
fi

source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

export PORT="${PORT:-8000}"
export FLASK_DEBUG="${FLASK_DEBUG:-1}"

echo ""
echo "======================================"
echo " SafeAlert Advanced — SMS + Voice SOS"
echo " http://127.0.0.1:${PORT}"
echo "======================================"
echo ""

python main.py
