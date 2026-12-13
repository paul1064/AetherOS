#!/usr/bin/env bash
# MIT License

set -euo pipefail

TARGET_DISK=""
ASSUME_YES=0
BOOT_PART_SIZE_MIB="${BOOT_PART_SIZE_MIB:-1024}"
SWAP_SIZE_GIB="${SWAP_SIZE_GIB:-8}"

usage() {
  cat <<'EOF'
usage: disk-layout.sh --disk /dev/nvme0n1 [--yes]

Creates a GPT disk layout suitable for AetherOS:
- EFI system partition
- swap partition
- Btrfs root partition
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --disk)
      TARGET_DISK="$2"
      shift 2
      ;;
    --yes)
      ASSUME_YES=1
      shift
      ;;
    *)
      usage
      exit 1
      ;;
  esac
done

if [[ -z "${TARGET_DISK}" ]]; then
  usage
  exit 1
fi

if [[ ! -b "${TARGET_DISK}" ]]; then
  echo "[ERROR] Disk not found: ${TARGET_DISK}"
  exit 1
fi

DISK_SIZE="$(lsblk -dn -o SIZE "${TARGET_DISK}" 2>/dev/null || echo "unknown")"
DISK_MODEL="$(lsblk -dn -o MODEL "${TARGET_DISK}" 2>/dev/null | xargs || echo "unknown")"
echo "[WARN] Target disk: ${TARGET_DISK} (Size: ${DISK_SIZE}, Model: ${DISK_MODEL})"

if [[ "${ASSUME_YES}" -ne 1 ]]; then
  CONFIRM_DISK=""
  read -r -p "ALL DATA ON ${TARGET_DISK} WILL BE DESTROYED. Type '${TARGET_DISK}' to continue: " CONFIRM_DISK
  if [[ "${CONFIRM_DISK}" != "${TARGET_DISK}" ]]; then
    echo "[INFO] Aborted disk partitioning."
    exit 1
  fi
fi

echo "[INFO] Partitioning ${TARGET_DISK}"
parted -s "${TARGET_DISK}" mklabel gpt
parted -s "${TARGET_DISK}" mkpart ESP fat32 1MiB "${BOOT_PART_SIZE_MIB}MiB"
parted -s "${TARGET_DISK}" set 1 esp on
parted -s "${TARGET_DISK}" mkpart swap linux-swap "${BOOT_PART_SIZE_MIB}MiB" "$((BOOT_PART_SIZE_MIB + SWAP_SIZE_GIB * 1024))MiB"
parted -s "${TARGET_DISK}" mkpart root btrfs "$((BOOT_PART_SIZE_MIB + SWAP_SIZE_GIB * 1024))MiB" 100%

if [[ "${TARGET_DISK}" =~ nvme ]]; then
  BOOT_PART="${TARGET_DISK}p1"
  SWAP_PART="${TARGET_DISK}p2"
  ROOT_PART="${TARGET_DISK}p3"
else
  BOOT_PART="${TARGET_DISK}1"
  SWAP_PART="${TARGET_DISK}2"
  ROOT_PART="${TARGET_DISK}3"
fi

mkfs.vfat -F 32 "${BOOT_PART}"
mkswap "${SWAP_PART}"
swapon "${SWAP_PART}"
mkfs.btrfs -f "${ROOT_PART}"

echo "[INFO] Layout complete"
echo "BOOT_PART=${BOOT_PART}"
echo "SWAP_PART=${SWAP_PART}"
echo "ROOT_PART=${ROOT_PART}"
