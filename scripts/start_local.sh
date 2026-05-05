#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND_PORT="${BACKEND_PORT:-5002}"
FRONTEND_PORT="${FRONTEND_PORT:-5001}"
SECRET_KEY_VALUE="${SECRET_KEY:-local-dev-secret}"
APP_TIMEZONE_VALUE="${APP_TIMEZONE:-+8}"
VENV_DIR="${ROOT_DIR}/.venv"
PYTHON_BIN=""
NODE_BIN=""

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

resolve_node_binary() {
  local candidates=()
  local bundled_node="/Users/sunhanwu/Documents/tools/node-v20.19.5-darwin-x64/bin/node"

  if [ -n "${NODE_BIN:-}" ]; then
    candidates+=("${NODE_BIN}")
  fi

  if [ -n "${NODEJS_BIN:-}" ]; then
    candidates+=("${NODEJS_BIN}")
  fi

  if command -v node >/dev/null 2>&1; then
    candidates+=("$(command -v node)")
  fi

  candidates+=("${bundled_node}")
  candidates+=("/opt/homebrew/bin/node" "/usr/local/bin/node")

  local candidate
  for candidate in "${candidates[@]}"; do
    if [ -x "${candidate}" ] && "${candidate}" -v >/dev/null 2>&1; then
      NODE_BIN="${candidate}"
      return 0
    fi
  done

  return 1
}

ensure_backend_dependencies() {
  if [ ! -d "${VENV_DIR}" ]; then
    echo "creating backend virtual environment at ${VENV_DIR}..."
    python3 -m venv "${VENV_DIR}"
  fi

  PYTHON_BIN="${VENV_DIR}/bin/python"
  if [ ! -x "${PYTHON_BIN}" ]; then
    echo "virtual environment python not found: ${PYTHON_BIN}"
    exit 1
  fi

  if ! "${PYTHON_BIN}" -m pip --version >/dev/null 2>&1; then
    echo "bootstrapping pip in virtual environment..."
    "${PYTHON_BIN}" -m ensurepip --upgrade
  fi

  if "${PYTHON_BIN}" -c "import flask" >/dev/null 2>&1; then
    return
  fi

  echo "installing backend dependencies..."
  "${PYTHON_BIN}" -m pip install -r requirements.txt
}

cleanup() {
  if [ -n "${BACKEND_PID:-}" ] && kill -0 "${BACKEND_PID}" >/dev/null 2>&1; then
    kill "${BACKEND_PID}" >/dev/null 2>&1 || true
  fi
}

require_cmd python3
require_cmd npm

if ! resolve_node_binary; then
  cat <<'EOF'
No usable Node.js runtime found.

Current PATH contains a broken node binary (likely from nodejs_wheel), which crashes at startup.
Please install a native Node.js build for your macOS, then rerun:

  brew install node

Or explicitly point to a working node binary:

  NODE_BIN=/path/to/node ./scripts/start_local.sh --timezone +1

Tip: verify your node first:

  /path/to/node -v
EOF
  exit 1
fi

echo "using node runtime: ${NODE_BIN}"
export PATH="$(dirname "${NODE_BIN}"):${PATH}"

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
"${PYTHON_BIN}" run.py &
BACKEND_PID=$!

echo "starting frontend on :${FRONTEND_PORT}"
cd "${ROOT_DIR}/frontend"
"${NODE_BIN}" ./node_modules/vite/bin/vite.js --host 0.0.0.0 --port "${FRONTEND_PORT}"
