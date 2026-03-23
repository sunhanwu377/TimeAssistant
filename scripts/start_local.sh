#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND_PORT="${BACKEND_PORT:-5002}"
FRONTEND_PORT="${FRONTEND_PORT:-5001}"
SECRET_KEY_VALUE="${SECRET_KEY:-local-dev-secret}"

require_cmd() {
  if ! command -v "$1" >/dev/null 2>&1; then
    echo "$1 is required"
    exit 1
  fi
}

cleanup() {
  if [ -n "${BACKEND_PID:-}" ] && kill -0 "${BACKEND_PID}" >/dev/null 2>&1; then
    kill "${BACKEND_PID}" >/dev/null 2>&1 || true
  fi
}

require_cmd python3
require_cmd npm

trap cleanup EXIT INT TERM

cd "${ROOT_DIR}"

if [ ! -d "${ROOT_DIR}/frontend/node_modules" ]; then
  echo "installing frontend dependencies..."
  (cd frontend && npm install)
fi

echo "starting backend on :${BACKEND_PORT}"
PORT="${BACKEND_PORT}" SECRET_KEY="${SECRET_KEY_VALUE}" python3 run.py &
BACKEND_PID=$!

echo "starting frontend on :${FRONTEND_PORT}"
cd "${ROOT_DIR}/frontend"
npx vite --host 0.0.0.0 --port "${FRONTEND_PORT}"
