#!/usr/bin/env bash
# Install optional local embedding dependencies (Linux / ModelScope)
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
VENV_PY="$ROOT/.venv/bin/python"
if [ ! -x "$VENV_PY" ]; then
  echo "ERROR: run bootstrap.sh first." >&2
  exit 1
fi

echo "Installing CPU-only PyTorch..."
"$VENV_PY" -m pip install torch==2.9.1 --index-url https://download.pytorch.org/whl/cpu

echo "Installing local embedding dependencies..."
"$VENV_PY" -m pip install -r requirements-local-embed.txt

echo "Done. First ingest will download the model into models/."
