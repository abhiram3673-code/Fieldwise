#!/bin/bash
set -eu
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
  "${PYTHON:-python3}" -m venv .venv
fi
if ! cmp -s requirements.txt .venv/installed.txt; then
 .venv/bin/python -m pip install -r requirements.txt
 cp requirements.txt .venv/installed.txt
fi
if [ "${1:-}" = "--ai" ]; then
  read -r -s -p "Gemini API key (hidden): " GEMINI_API_KEY
  echo
  export GEMINI_API_KEY
fi
exec .venv/bin/python run.py
