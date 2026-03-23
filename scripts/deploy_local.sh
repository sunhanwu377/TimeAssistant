#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="${ROOT_DIR}/.env"

generate_secret() {
  if command -v openssl >/dev/null 2>&1; then
    openssl rand -hex 32
    return
  fi

  python3 - <<'PY'
import secrets
print(secrets.token_hex(32))
PY
}

if ! command -v docker >/dev/null 2>&1; then
  echo "docker is required"
  exit 1
fi

if ! docker compose version >/dev/null 2>&1; then
  echo "docker compose is required"
  exit 1
fi

if [ ! -f "${ENV_FILE}" ]; then
  cp "${ROOT_DIR}/.env.example" "${ENV_FILE}"
  secret="$(generate_secret)"
  sed -i.bak "s/^SECRET_KEY=.*/SECRET_KEY=${secret}/" "${ENV_FILE}"
  rm -f "${ENV_FILE}.bak"
  echo "generated ${ENV_FILE}"
fi

cd "${ROOT_DIR}"
docker compose up --build -d

echo "API:  http://localhost:5001"
echo "Web:  http://localhost:5001"
