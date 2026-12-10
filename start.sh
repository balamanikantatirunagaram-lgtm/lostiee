#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PORT="${PORT:-8080}"
cd "$ROOT_DIR/backend"
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 &
BACKEND_PID=$!
FRONTEND_PID=""

cleanup() {
  if [[ -n "$FRONTEND_PID" ]]; then
    kill "$FRONTEND_PID" 2>/dev/null || true
  fi
  kill "$BACKEND_PID" 2>/dev/null || true
}
trap cleanup EXIT
trap 'exit 0' INT TERM

for ((attempt = 0; attempt < 20; attempt++)); do
  kill -0 "$BACKEND_PID" 2>/dev/null || exit 1
  if curl --fail --silent http://127.0.0.1:8000/health >/dev/null; then
    break
  fi
  sleep 0.5
done
curl --fail --silent http://127.0.0.1:8000/health >/dev/null

cd "$ROOT_DIR"
node node_modules/next/dist/bin/next start -H 0.0.0.0 -p "$PORT" &
FRONTEND_PID=$!
wait -n "$BACKEND_PID" "$FRONTEND_PID"
