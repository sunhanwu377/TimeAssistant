#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

usage() {
  cat <<'EOF'
Usage: ./scripts/release_version.sh <version>

Example:
  ./scripts/release_version.sh 1.6.9

This script updates the canonical app version and mirrored documentation
references. It does not create commits or tags automatically.
EOF
}

if [ "$#" -ne 1 ]; then
  usage
  exit 1
fi

NEW_VERSION="$1"

case "${NEW_VERSION}" in
  ''|*[!0-9.]*|*.*.*.*|.*|*.)
    echo "version must be in semantic version format: X.Y.Z"
    exit 1
    ;;
esac

OLD_VERSION="$(sed -n 's/^VERSION = "\(.*\)"/\1/p' "${ROOT_DIR}/app/core/version.py")"
if [ -z "${OLD_VERSION}" ]; then
  echo "failed to read current version from app/core/version.py"
  exit 1
fi

if [ "${OLD_VERSION}" = "${NEW_VERSION}" ]; then
  echo "version is already ${NEW_VERSION}"
  exit 0
fi

export ROOT_DIR OLD_VERSION NEW_VERSION
python3 <<'PY'
from pathlib import Path
import os

root = Path(os.environ["ROOT_DIR"])
old = os.environ["OLD_VERSION"]
new = os.environ["NEW_VERSION"]

files = [
    root / "app/core/version.py",
    root / "README.md",
    root / "docs/development.md",
]

for path in files:
    text = path.read_text(encoding="utf-8")
    if new in text and old not in text:
        continue
    updated = text.replace(old, new)
    if text == updated:
        raise SystemExit(f"neither version string {old} nor {new} found in {path}")
    path.write_text(updated, encoding="utf-8")
PY

echo "updated version references: ${OLD_VERSION} -> ${NEW_VERSION}"
echo
echo "next steps:"
echo "  git add app/core/version.py README.md docs/development.md"
echo "  git commit -m \"Release v${NEW_VERSION}\""
echo "  git tag -a v${NEW_VERSION} -m \"Release v${NEW_VERSION}\""
echo "  git push origin <branch>"
echo "  git push origin v${NEW_VERSION}"
