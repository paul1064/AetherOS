#!/usr/bin/env bash
# MIT License

set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
ISO_PATH="${1:-}"
shift || true

if [[ -z "${ISO_PATH}" ]]; then
  echo "usage: bash iso/verify-iso-qemu.sh <path-to-iso> [--mode uefi-secureboot|uefi|bios|both|all] [--timeout 360] [--report path]"
  exit 1
fi

if ! command -v qemu-system-x86_64 >/dev/null 2>&1; then
  echo "[ERROR] qemu-system-x86_64 is required."
  exit 1
fi

exec python3 "${SCRIPT_DIR}/qemu_boot_harness.py" "${ISO_PATH}" "$@"
