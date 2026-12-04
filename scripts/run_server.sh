#!/usr/bin/env bash
# Start API + Web UI (Linux / ModelScope)
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
VENV_PY="$ROOT/.venv/bin/python"
if [ ! -x "$VENV_PY" ]; then
  echo "ERROR: virtual environment not found. Run 'bash scripts/bootstrap.sh' first." >&2
  exit 1
fi
PORT="${RAG_PORT:-8000}"
echo "Starting server at http://0.0.0.0:$PORT"
exec "$VENV_PY" -m uvicorn app.api.server:app --host 0.0.0.0 --port "$PORT"
