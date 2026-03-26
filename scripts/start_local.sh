#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND_PORT="${BACKEND_PORT:-5002}"
FRONTEND_PORT="${FRONTEND_PORT:-5001}"
SECRET_KEY_VALUE="${SECRET_KEY:-local-dev-secret}"
APP_TIMEZONE_VALUE="${APP_TIMEZONE:-+8}"

usage() {
  cat <<'EOF'
Usage: ./scripts/start_local.sh [--timezone <tz>]

Options:
  --timezone <tz>   Application and scheduler timezone, e.g. +8, -5, Asia/Tokyo
EOF
}

require_cmd() {
  if ! command -v "$1" >/dev/null 2>&1; then
    echo "$1 is required"
    exit 1
  fi
}

ensure_backend_dependencies() {
  if python3 -c "import flask" >/dev/null 2>&1; then
    return
  fi

  echo "installing backend dependencies..."
  if ! python3 -m pip --version >/dev/null 2>&1; then
    echo "python3 -m pip is required to install backend dependencies"
    exit 1
  fi
  python3 -m pip install -r requirements.txt
}

cleanup() {
  if [ -n "${BACKEND_PID:-}" ] && kill -0 "${BACKEND_PID}" >/dev/null 2>&1; then
    kill "${BACKEND_PID}" >/dev/null 2>&1 || true
  fi
}

require_cmd python3
require_cmd npm

while [ "$#" -gt 0 ]; do
  case "$1" in
    --timezone)
      if [ "$#" -lt 2 ]; then
        echo "--timezone requires a value"
        exit 1
      fi
      APP_TIMEZONE_VALUE="$2"
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "unknown argument: $1"
      usage
      exit 1
      ;;
  esac
done

trap cleanup EXIT INT TERM

cd "${ROOT_DIR}"

ensure_backend_dependencies

if [ ! -d "${ROOT_DIR}/frontend/node_modules" ]; then
  echo "installing frontend dependencies..."
  (cd frontend && npm install)
fi

echo "starting backend on :${BACKEND_PORT} (timezone: ${APP_TIMEZONE_VALUE})"
PORT="${BACKEND_PORT}" \
SECRET_KEY="${SECRET_KEY_VALUE}" \
APP_TIMEZONE="${APP_TIMEZONE_VALUE}" \
SCHEDULER_TIMEZONE="${APP_TIMEZONE_VALUE}" \
TZ="${TZ:-Asia/Shanghai}" \
python3 run.py &
BACKEND_PID=$!

echo "starting frontend on :${FRONTEND_PORT}"
cd "${ROOT_DIR}/frontend"
npx vite --host 0.0.0.0 --port "${FRONTEND_PORT}"
