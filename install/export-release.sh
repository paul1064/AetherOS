#!/usr/bin/env bash
# MIT License

set -euo pipefail

SCRIPT_PATH="$(readlink -f -- "${BASH_SOURCE[0]}" 2>/dev/null || printf '%s' "${BASH_SOURCE[0]}")"
SCRIPT_DIR="$(cd -- "$(dirname -- "${SCRIPT_PATH}")" && pwd)"
PROJECT_ROOT="$(cd -- "${SCRIPT_DIR}/.." && pwd)"
OUTPUT_DIR="${1:-${PROJECT_ROOT}/dist}"
VERSION="$(cat "${PROJECT_ROOT}/VERSION")"
ARCHIVE_NAME="aetheros-${VERSION}.tar.gz"

mkdir -p "${OUTPUT_DIR}"

tar \
  --exclude=".venv" \
  --exclude="data/reports/*" \
  --exclude="runtime/logs/*" \
  -czf "${OUTPUT_DIR}/${ARCHIVE_NAME}" \
  -C "${PROJECT_ROOT}" \
  .

cat > "${OUTPUT_DIR}/SHA256SUMS" <<EOF
$(sha256sum "${OUTPUT_DIR}/${ARCHIVE_NAME}")
EOF

echo "${OUTPUT_DIR}/${ARCHIVE_NAME}"
