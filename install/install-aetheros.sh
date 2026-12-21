#!/usr/bin/env bash
# MIT License

set -euo pipefail

SCRIPT_PATH="$(readlink -f -- "${BASH_SOURCE[0]}" 2>/dev/null || printf '%s' "${BASH_SOURCE[0]}")"
SCRIPT_DIR="$(cd -- "$(dirname -- "${SCRIPT_PATH}")" && pwd)"
PROJECT_ROOT="$(cd -- "${SCRIPT_DIR}/.." && pwd)"
TARGET_MOUNT=""
TARGET_DISK=""
TARGET_USER="${SUDO_USER:-aether}"
DO_PARTITION="false"
EXPERIMENTAL_PARTITION="false"

usage() {
  cat <<'EOF'
usage: install-aetheros.sh --root-mount /mnt/aether-target [--user aether]
       install-aetheros.sh --root-mount /mnt/aether-target --disk /dev/nvme0n1 --partition --i-understand-experimental

Modes:
- Overlay install (supported): provide --root-mount pointing to an existing
  mounted Debian 12 root filesystem (must already contain /bin/bash, kernel,
  and bootloader).
- Disk layout skeleton (experimental): --disk + --partition ONLY creates a
  blank GPT/Btrfs partition layout and copies /opt/aetheros; it does NOT run
  debootstrap or install a kernel/GRUB. Requires --i-understand-experimental.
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
    --i-understand-experimental)
      EXPERIMENTAL_PARTITION="true"
      shift 1
      ;;
    --user)
      TARGET_USER="$2"
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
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
    echo "[ERROR] --partition requires --disk <device>"
    exit 1
  fi
  if [[ "${EXPERIMENTAL_PARTITION}" != "true" ]]; then
    cat >&2 <<'EOF'
[ERROR] Refusing to wipe/partition disk without --i-understand-experimental.
        --partition currently creates only a blank GPT/Btrfs skeleton and copies /opt/aetheros;
        it does NOT install a Debian base OS (debootstrap), Linux kernel, or GRUB bootloader.
        For a supported installation, install Debian 12 onto your target partition first,
        mount it at --root-mount /mnt/aether-target, and re-run WITHOUT --partition.
EOF
    exit 1
  fi

  bash "${PROJECT_ROOT}/install/disk-layout.sh" --disk "${TARGET_DISK}"

  if [[ "${TARGET_DISK}" =~ nvme ]]; then
    ROOT_PART="${TARGET_DISK}p3"
  else
    ROOT_PART="${TARGET_DISK}3"
  fi

  bash "${PROJECT_ROOT}/install/btrfs-layout.sh" --root-part "${ROOT_PART}" --mount "${TARGET_MOUNT}"
else
  # Overlay install mode: verify an installed Debian root exists BEFORE modifying anything
  if [[ ! -d "${TARGET_MOUNT}" || ! -x "${TARGET_MOUNT}/bin/bash" ]]; then
    cat >&2 <<EOF
[ERROR] Target root '${TARGET_MOUNT}' does not contain an installed Linux base OS (${TARGET_MOUNT}/bin/bash missing).
        Overlay installation requires an existing mounted Debian 12 root filesystem (with /bin/bash, kernel, and GRUB).
        Mount your existing Debian root at '${TARGET_MOUNT}' and retry.
EOF
    exit 1
  fi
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

if [[ -x "${TARGET_MOUNT}/bin/bash" ]]; then
  chroot "${TARGET_MOUNT}" /bin/bash -lc "if id -u '${TARGET_USER}' >/dev/null 2>&1; then chown -R '${TARGET_USER}:${TARGET_USER}' /opt/aetheros; fi"
else
  echo "[WARN] ${TARGET_MOUNT}/bin/bash not found (experimental blank partition mode)."
  echo "[WARN] Skipping chroot ownership step. You must install Debian base OS (debootstrap), kernel, and GRUB into ${TARGET_MOUNT} before booting."
fi

cat > "${TARGET_INSTALL_DIR}/install/POST_INSTALL.txt" <<EOF
AetherOS project copied successfully to /opt/aetheros.

Next steps inside the target system:
1. sudo bash /opt/aetheros/bootstrap/prepare-base.sh
2. sudo bash /opt/aetheros/bootstrap/firstboot.sh
3. Or render units directly: sudo bash /opt/aetheros/install/install-systemd-units.sh --root /opt/aetheros --user ${TARGET_USER} --mode host
EOF

echo "[INFO] AetherOS payload copied to ${TARGET_INSTALL_DIR}"
echo "[INFO] Post-install instructions written to ${TARGET_INSTALL_DIR}/install/POST_INSTALL.txt"
