#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PORT="${PORT:-8080}"

# Start FastAPI backend on internal port 8000
cd "$ROOT_DIR/backend"
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 &
BACKEND_PID=$!

cleanup() {
  kill "$BACKEND_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

# Wait briefly for FastAPI health check
for i in $(seq 1 20); do
  if curl -fsS http://127.0.0.1:8000/health >/dev/null 2>&1; then
    break
  fi
  sleep 0.5
done

# Start Next.js unified frontend + API proxy on public $PORT (Cloud Run / local)
cd "$ROOT_DIR"
exec npx next start -H 0.0.0.0 -p "$PORT"
