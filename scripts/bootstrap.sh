#!/usr/bin/env bash
# RAG platform bootstrap for Linux / macOS / ModelScope Notebook
# Usage: bash scripts/bootstrap.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
echo "Bootstrapping RAG platform at: $ROOT"

PYTHON="${PYTHON:-python3}"
if ! command -v "$PYTHON" >/dev/null 2>&1; then
  echo "ERROR: python3 not found. Install Python 3.11+ first." >&2
  exit 1
fi

VERSION="$($PYTHON -c 'import sys; print("%d.%d" % sys.version_info[:2])')"
MAJOR="${VERSION%%.*}"
MINOR="${VERSION##*.}"
if [ "$MAJOR" -lt 3 ] || { [ "$MAJOR" -eq 3 ] && [ "$MINOR" -lt 11 ]; }; then
  echo "ERROR: Python >=3.11 required (LangChain 1.5). Current: $VERSION" >&2
  exit 1
fi
echo "Python $VERSION OK"

echo "Creating virtual environment..."
"$PYTHON" -m venv .venv
VENV_PY="$ROOT/.venv/bin/python"

"$VENV_PY" -m pip install --upgrade pip
"$VENV_PY" -m pip install -r requirements.txt

if [ ! -f .env ]; then
  cp .env.example .env
  echo "Created .env from template - fill in your API key before real Q&A."
fi

"$VENV_PY" -m pip freeze > requirements.lock.txt
echo "Wrote requirements.lock.txt"

echo "Running doctor..."
"$VENV_PY" -m app.doctor

echo "Bootstrap complete."
