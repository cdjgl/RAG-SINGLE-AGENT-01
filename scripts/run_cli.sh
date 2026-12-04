#!/usr/bin/env bash
# Start CLI (Linux / ModelScope)
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
VENV_PY="$ROOT/.venv/bin/python"
if [ ! -x "$VENV_PY" ]; then
  echo "ERROR: virtual environment not found. Run 'bash scripts/bootstrap.sh' first." >&2
  exit 1
fi
exec "$VENV_PY" -m app.cli
