#!/usr/bin/env bash
# MIT License

set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "${SCRIPT_DIR}/.." && pwd)"
TARGET_MOUNT=""
TARGET_DISK=""
TARGET_USER="${SUDO_USER:-aether}"
DO_PARTITION="false"

usage() {
  cat <<'EOF'
usage: install-aetheros.sh --root-mount /mnt/aether-target [--disk /dev/nvme0n1] [--partition] [--user aether]

Modes:
- existing mounted target root: provide --root-mount only
- fresh disk install skeleton: provide --disk and --partition
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --root-mount)
      TARGET_MOUNT="$2"
      shift 2
      ;;
    --disk)
      TARGET_DISK="$2"
      shift 2
      ;;
    --partition)
      DO_PARTITION="true"
      shift 1
      ;;
    --user)
      TARGET_USER="$2"
      shift 2
      ;;
    *)
      usage
      exit 1
      ;;
  esac
done

if [[ -z "${TARGET_MOUNT}" ]]; then
  usage
  exit 1
fi

if [[ "${EUID}" -ne 0 ]]; then
  echo "[ERROR] Run as root"
  exit 1
fi

if [[ "${DO_PARTITION}" == "true" ]]; then
  if [[ -z "${TARGET_DISK}" ]]; then
    echo "[ERROR] --partition requires --disk"
    exit 1
  fi

  bash "${PROJECT_ROOT}/install/disk-layout.sh" --disk "${TARGET_DISK}"

  if [[ "${TARGET_DISK}" =~ nvme ]]; then
    ROOT_PART="${TARGET_DISK}p3"
  else
    ROOT_PART="${TARGET_DISK}3"
  fi

  bash "${PROJECT_ROOT}/install/btrfs-layout.sh" --root-part "${ROOT_PART}" --mount "${TARGET_MOUNT}"
fi

TARGET_INSTALL_DIR="${TARGET_MOUNT}/opt/aetheros"
mkdir -p "${TARGET_INSTALL_DIR}"
rsync -a --delete \
  --exclude '.git' \
  --exclude '.venv' \
  --exclude 'dist' \
  --exclude 'iso/work' \
  --exclude 'runtime/logs/*' \
  "${PROJECT_ROOT}/" \
  "${TARGET_INSTALL_DIR}/"

chroot "${TARGET_MOUNT}" /bin/bash -lc "chown -R ${TARGET_USER}:${TARGET_USER} /opt/aetheros"

cat > "${TARGET_INSTALL_DIR}/install/POST_INSTALL.txt" <<EOF
AetherOS project copied successfully to /opt/aetheros.

Next steps inside the target system:
1. sudo bash /opt/aetheros/bootstrap/prepare-base.sh
2. sudo bash /opt/aetheros/bootstrap/firstboot.sh
3. Or render units directly: sudo bash /opt/aetheros/install/install-systemd-units.sh --root /opt/aetheros --user ${TARGET_USER} --mode host
EOF

echo "[INFO] AetherOS payload copied to ${TARGET_INSTALL_DIR}"
echo "[INFO] Post-install instructions written to ${TARGET_INSTALL_DIR}/install/POST_INSTALL.txt"
