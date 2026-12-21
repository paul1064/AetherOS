#!/usr/bin/env bash
# MIT License

set -euo pipefail

TARGET_ROOT="${1:-/}"
SNAPSHOT_DIR="${2:-/.snapshots}"
LABEL="${3:-manual}"

if [[ "${AETHER_MODE:-host}" == "live" ]]; then
  echo "[INFO] Live mode active; skipping Btrfs snapshot."
  exit 0
fi

FSTYPE=""
if command -v findmnt >/dev/null 2>&1; then
  FSTYPE="$(findmnt -n -o FSTYPE "${TARGET_ROOT}" 2>/dev/null || true)"
fi

if [[ "${FSTYPE}" != "btrfs" ]] || ! command -v btrfs >/dev/null 2>&1; then
  echo "[INFO] Filesystem at ${TARGET_ROOT} is not Btrfs (${FSTYPE:-unknown}); skipping snapshot."
  exit 0
fi

TIMESTAMP="$(date +%Y%m%d-%H%M%S)"
SOURCE_SUBVOL="${TARGET_ROOT}"
DESTINATION="${SNAPSHOT_DIR}/${TIMESTAMP}-${LABEL}"

mkdir -p "${SNAPSHOT_DIR}"
btrfs subvolume snapshot -r "${SOURCE_SUBVOL}" "${DESTINATION}"
echo "${DESTINATION}"
