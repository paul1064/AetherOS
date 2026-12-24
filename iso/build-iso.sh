#!/usr/bin/env bash
# MIT License
# Reproducible hybrid UEFI + Legacy BIOS USB-bootable Live ISO builder for AetherOS.

set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "${SCRIPT_DIR}/.." && pwd)"

PROFILE="minimal"
OUTPUT_DIR="${REPO_ROOT}/dist"
WORK_DIR="${REPO_ROOT}/iso/work"
MIRROR="http://deb.debian.org/debian"
SUITE="bookworm"
ARCH="amd64"
VOLID="AETHEROS_LIVE"
LIVE_USER="aether"
LIVE_PASS="aether"
LIVE_HOSTNAME="aetheros-live"

usage() {
  cat <<'EOF'
usage: sudo bash iso/build-iso.sh [options]

Options:
  --profile <minimal|desktop>  Build profile (default: minimal)
  --output <dir>               Output directory for ISO and manifests (default: dist)
  --work <dir>                 Working directory for chroot & staging (default: iso/work)
  --mirror <url>               Debian APT mirror (default: http://deb.debian.org/debian)
  --help                       Show this help
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --profile)
      PROFILE="$2"
      shift 2
      ;;
    --output)
      OUTPUT_DIR="$2"
      shift 2
      ;;
    --work)
      WORK_DIR="$2"
      shift 2
      ;;
    --mirror)
      MIRROR="$2"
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

if [[ "${PROFILE}" != "minimal" && "${PROFILE}" != "desktop" ]]; then
  echo "[ERROR] --profile must be 'minimal' or 'desktop'"
  exit 1
fi

if [[ "${EUID}" -ne 0 ]]; then
  echo "[ERROR] Run iso/build-iso.sh as root (e.g. sudo bash iso/build-iso.sh)."
  exit 1
fi

mkdir -p "${OUTPUT_DIR}" "${WORK_DIR}"
OUTPUT_DIR="$(cd -- "${OUTPUT_DIR}" && pwd)"
WORK_DIR="$(cd -- "${WORK_DIR}" && pwd)"

VERSION="$(tr -d '[:space:]' < "${REPO_ROOT}/VERSION")"
GIT_COMMIT="$(git -c "safe.directory=${REPO_ROOT}" -C "${REPO_ROOT}" rev-parse --short HEAD 2>/dev/null || echo "unknown")"
ISO_NAME="aetheros-live-${VERSION}-${ARCH}.iso"
ISO_PATH="${OUTPUT_DIR}/${ISO_NAME}"
MANIFEST_PATH="${OUTPUT_DIR}/aetheros-live-${VERSION}-${ARCH}.manifest.json"
SHA_PATH="${OUTPUT_DIR}/SHA256SUMS"

CHROOT_DIR="${WORK_DIR}/chroot"
ISO_STAGE="${WORK_DIR}/iso_stage"
BOOT_TMP="${WORK_DIR}/boot_tmp"
MOUNTS_ACTIVE=0

unmount_chroot() {
  if [[ "${MOUNTS_ACTIVE}" -eq 1 || -d "${CHROOT_DIR}" ]]; then
    for sub in dev/pts dev sys proc; do
      if mountpoint -q "${CHROOT_DIR}/${sub}" 2>/dev/null; then
        umount "${CHROOT_DIR}/${sub}" 2>/dev/null || umount -lf "${CHROOT_DIR}/${sub}" 2>/dev/null || true
      fi
    done
    MOUNTS_ACTIVE=0
  fi
}

cleanup() {
  local rc=$?
  unmount_chroot
  if [[ "${rc}" -ne 0 ]]; then
    echo "[ERROR] Build failed with exit code ${rc}; chroot mounts cleaned up."
  fi
}
trap cleanup EXIT

log_step() {
  echo
  echo "================================================================"
  echo "[AetherOS ISO] $*"
  echo "================================================================"
}

preflight_check() {
  log_step "1/9 Preflight host tool check"
  local missing=0
  for cmd in debootstrap mksquashfs xorriso grub-mkstandalone mkfs.vfat mcopy mmd rsync python3; do
    if ! command -v "${cmd}" >/dev/null 2>&1; then
      echo "[ERROR] Missing required host tool: ${cmd}"
      missing=1
    fi
  done
  for path in \
    /usr/lib/grub/i386-pc/boot_hybrid.img \
    /usr/lib/grub/i386-pc/cdboot.img \
    /usr/lib/grub/x86_64-efi; do
    if [[ ! -e "${path}" ]]; then
      echo "[ERROR] Missing required GRUB asset: ${path}"
      missing=1
    fi
  done
  if [[ "${missing}" -ne 0 ]]; then
    exit 1
  fi
  echo "[OK] All host build tools and GRUB assets verified."
}

bootstrap_rootfs() {
  log_step "2/9 Bootstrapping Debian ${SUITE} (${ARCH}, minbase)"
  unmount_chroot
  rm -rf "${CHROOT_DIR}" "${ISO_STAGE}" "${BOOT_TMP}"
  mkdir -p "${CHROOT_DIR}" "${ISO_STAGE}/live" "${ISO_STAGE}/boot/grub" "${ISO_STAGE}/EFI/BOOT" "${BOOT_TMP}"

  local debootstrap_args=("--arch=${ARCH}" "--variant=minbase")
  if [[ -f /usr/share/keyrings/debian-archive-keyring.gpg ]]; then
    debootstrap_args+=("--keyring=/usr/share/keyrings/debian-archive-keyring.gpg")
  fi
  debootstrap "${debootstrap_args[@]}" "${SUITE}" "${CHROOT_DIR}" "${MIRROR}"
}

install_chroot_resolv_conf() {
  # GitHub-hosted Ubuntu 24.04 runners use systemd-resolved (127.0.0.53).
  # That stub address is unreachable inside the debootstrap chroot, so APT
  # would fail during package installation unless we install routable DNS.
  local dest="${CHROOT_DIR}/etc/resolv.conf"
  rm -f "${dest}"
  if [[ -s /run/systemd/resolve/resolv.conf ]]; then
    cp /run/systemd/resolve/resolv.conf "${dest}"
  elif [[ -e /etc/resolv.conf ]]; then
    cp -L /etc/resolv.conf "${dest}"
  fi
  if [[ ! -s "${dest}" ]] || grep -Eq 'nameserver[[:space:]]+127\.' "${dest}"; then
    cat > "${dest}" <<'EOF'
nameserver 1.1.1.1
nameserver 8.8.8.8
EOF
  fi
}

mount_chroot() {
  mount --bind /proc "${CHROOT_DIR}/proc"
  mount --bind /sys "${CHROOT_DIR}/sys"
  mount --bind /dev "${CHROOT_DIR}/dev"
  mount --bind /dev/pts "${CHROOT_DIR}/dev/pts"
  MOUNTS_ACTIVE=1
}

install_packages() {
  log_step "3/9 Installing curated packages (profile=${PROFILE})"
  cat > "${CHROOT_DIR}/etc/apt/sources.list" <<EOF
deb ${MIRROR} ${SUITE} main contrib non-free-firmware
deb ${MIRROR} ${SUITE}-updates main contrib non-free-firmware
deb http://security.debian.org/debian-security ${SUITE}-security main contrib non-free-firmware
EOF

  cat > "${CHROOT_DIR}/usr/sbin/policy-rc.d" <<'EOF'
#!/bin/sh
exit 101
EOF
  chmod 0755 "${CHROOT_DIR}/usr/sbin/policy-rc.d"

  install_chroot_resolv_conf
  mount_chroot

  local base_pkgs=(
    linux-image-amd64
    live-boot
    live-boot-initramfs-tools
    systemd-sysv
    dbus
    udev
    kmod
    initramfs-tools
    firmware-linux-free
    firmware-iwlwifi
    firmware-realtek
    network-manager
    wpasupplicant
    wireless-tools
    rfkill
    iproute2
    iputils-ping
    dnsutils
    ca-certificates
    curl
    openssh-client
    avahi-daemon
    btrfs-progs
    parted
    dosfstools
    e2fsprogs
    rsync
    pciutils
    usbutils
    smartmontools
    lm-sensors
    procps
    acl
    python3
    python3-venv
    python3-pip
    sqlite3
    jq
    sudo
    locales
    console-setup
    kbd
    tmux
    nano
    less
    dialog
    shim-signed
    grub-efi-amd64-signed
    mokutil
  )

  if [[ "${PROFILE}" == "desktop" ]]; then
    base_pkgs+=(
      sway
      waybar
      foot
      fuzzel
      seatd
      chromium
      fonts-dejavu-core
      fonts-liberation
      libgl1-mesa-dri
    )
  fi

  chroot "${CHROOT_DIR}" env DEBIAN_FRONTEND=noninteractive apt-get update
  chroot "${CHROOT_DIR}" env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends "${base_pkgs[@]}"
}

configure_live_os() {
  log_step "4/9 Applying Atlas-inspired OS hardening, debloat, and live user setup"

  echo "${LIVE_HOSTNAME}" > "${CHROOT_DIR}/etc/hostname"
  cat > "${CHROOT_DIR}/etc/hosts" <<EOF
127.0.0.1 localhost
127.0.1.1 ${LIVE_HOSTNAME}
::1       localhost ip6-localhost ip6-loopback
EOF

  echo "en_US.UTF-8 UTF-8" > "${CHROOT_DIR}/etc/locale.gen"
  chroot "${CHROOT_DIR}" locale-gen
  echo "LANG=en_US.UTF-8" > "${CHROOT_DIR}/etc/default/locale"
  ln -sf /usr/share/zoneinfo/UTC "${CHROOT_DIR}/etc/localtime"

  chroot "${CHROOT_DIR}" id -u "${LIVE_USER}" >/dev/null 2>&1 || \
    chroot "${CHROOT_DIR}" useradd -m -s /bin/bash -G sudo,audio,video,netdev,plugdev "${LIVE_USER}"
  echo "${LIVE_USER}:${LIVE_PASS}" | chroot "${CHROOT_DIR}" chpasswd

  cat > "${CHROOT_DIR}/etc/sudoers.d/aetheros-live" <<EOF
${LIVE_USER} ALL=(ALL) NOPASSWD: ALL
EOF
  chmod 0440 "${CHROOT_DIR}/etc/sudoers.d/aetheros-live"

  if ! grep -q "^${LIVE_USER}:" "${CHROOT_DIR}/etc/subuid" 2>/dev/null; then
    echo "${LIVE_USER}:100000:65536" >> "${CHROOT_DIR}/etc/subuid"
  fi
  if ! grep -q "^${LIVE_USER}:" "${CHROOT_DIR}/etc/subgid" 2>/dev/null; then
    echo "${LIVE_USER}:100000:65536" >> "${CHROOT_DIR}/etc/subgid"
  fi

  cat > "${CHROOT_DIR}/etc/sysctl.d/99-aetheros-live.conf" <<'EOF'
# Atlas-inspired AetherOS Live tuning & hardening baseline
vm.swappiness=10
fs.inotify.max_user_instances=8192
fs.inotify.max_user_watches=1048576
kernel.kptr_restrict=1
fs.suid_dumpable=0
EOF

  cat > "${CHROOT_DIR}/etc/profile.d/aetheros.sh" <<'EOF'
export AETHER_ROOT=/opt/aetheros
export AETHER_MODE=live
export AETHER_USER=aether
export AETHER_DATA_DIR=/var/lib/aetheros
export AETHER_RUNTIME_DIR=/run/aetheros
export AETHER_LOG_DIR=/var/log/aetheros
export AETHER_VECTOR_BACKEND=sqlite
export PATH="/opt/aetheros/.venv/bin:/opt/aetheros/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
EOF
  chmod 0644 "${CHROOT_DIR}/etc/profile.d/aetheros.sh"

  mkdir -p "${CHROOT_DIR}/etc/systemd/system/getty@tty1.service.d"
  cat > "${CHROOT_DIR}/etc/systemd/system/getty@tty1.service.d/autologin.conf" <<EOF
[Service]
ExecStart=
ExecStart=-/sbin/agetty --autologin ${LIVE_USER} --noclear %I \$TERM
EOF

  cat > "${CHROOT_DIR}/home/${LIVE_USER}/.bash_profile" <<'EOF'
if [[ -f "${HOME}/.bashrc" ]]; then
  source "${HOME}/.bashrc"
fi
if [[ -z "${AETHER_LIVE_HUB_ACTIVE:-}" ]] && [[ "$(tty 2>/dev/null || true)" == "/dev/tty1" ]] && command -v aether-live-hub >/dev/null 2>&1; then
  export AETHER_LIVE_HUB_ACTIVE=1
  aether-live-hub
fi
EOF
  chroot "${CHROOT_DIR}" chown "${LIVE_USER}:${LIVE_USER}" "/home/${LIVE_USER}/.bash_profile"

  # Mask boot blockers and noisy background update timers in live mode
  for unit in \
    NetworkManager-wait-online.service \
    systemd-networkd-wait-online.service \
    apt-daily.timer \
    apt-daily-upgrade.timer; do
    chroot "${CHROOT_DIR}" systemctl mask "${unit}" 2>/dev/null || true
  done

  # Security hygiene: live credentials (aether/aether + passwordless sudo) are public;
  # ensure SSH daemon stays disabled by default unless explicitly enabled by the user.
  for ssh_unit in ssh.service ssh.socket sshd.service; do
    chroot "${CHROOT_DIR}" systemctl disable "${ssh_unit}" 2>/dev/null || true
    chroot "${CHROOT_DIR}" systemctl mask "${ssh_unit}" 2>/dev/null || true
  done

  chroot "${CHROOT_DIR}" systemctl enable NetworkManager.service 2>/dev/null || true
  chroot "${CHROOT_DIR}" systemctl enable serial-getty@ttyS0.service 2>/dev/null || true
}

install_aetheros_payload() {
  log_step "5/9 Installing AetherOS payload into /opt/aetheros"
  mkdir -p "${CHROOT_DIR}/opt/aetheros"
  rsync -a \
    --exclude '.git' \
    --exclude 'dist' \
    --exclude 'iso/work' \
    --exclude '.venv' \
    --exclude 'data' \
    --exclude 'runtime' \
    --exclude '__pycache__' \
    --exclude '*.pyc' \
    "${REPO_ROOT}/" "${CHROOT_DIR}/opt/aetheros/"

  chmod +x \
    "${CHROOT_DIR}/opt/aetheros/install.sh" \
    "${CHROOT_DIR}/opt/aetheros/bootstrap/"*.sh \
    "${CHROOT_DIR}/opt/aetheros/install/"*.sh \
    "${CHROOT_DIR}/opt/aetheros/bin/"* \
    "${CHROOT_DIR}/opt/aetheros/containers/subagent-base/run_subagent.sh"

  chroot "${CHROOT_DIR}" python3 -m venv /opt/aetheros/.venv
  chroot "${CHROOT_DIR}" /opt/aetheros/.venv/bin/pip install --no-cache-dir --upgrade pip setuptools wheel
  chroot "${CHROOT_DIR}" /opt/aetheros/.venv/bin/pip install --no-cache-dir -r /opt/aetheros/requirements/live.txt

  for exe in "${CHROOT_DIR}/opt/aetheros/bin/"*; do
    base="$(basename "${exe}")"
    ln -sf "/opt/aetheros/bin/${base}" "${CHROOT_DIR}/usr/local/bin/${base}"
  done
  ln -sf /opt/aetheros/install/install-aetheros.sh "${CHROOT_DIR}/usr/local/bin/aetheros-install"

  if [[ "${PROFILE}" == "desktop" ]]; then
    chroot "${CHROOT_DIR}" env AETHER_USER="${LIVE_USER}" bash /opt/aetheros/install/install-desktop-session.sh
    # Keep /bin/login and bash_profile unchanged so Drop-to-Bash can merge independently.
    # profile.d runs first on the TTY1 login shell and starts the graphical session.
    cat > "${CHROOT_DIR}/etc/profile.d/zz-aetheros-live-session.sh" <<'EOF'
if [[ -z "${AETHER_LIVE_SESSION_ACTIVE:-}" ]] && [[ "$(tty 2>/dev/null || true)" == "/dev/tty1" ]] && command -v aether-live-login >/dev/null 2>&1; then
  export AETHER_LIVE_SESSION_ACTIVE=1
  exec aether-live-login
fi
EOF
    chmod 0644 "${CHROOT_DIR}/etc/profile.d/zz-aetheros-live-session.sh"
  fi

  chroot "${CHROOT_DIR}" bash /opt/aetheros/install/install-systemd-units.sh \
    --root /opt/aetheros \
    --user "${LIVE_USER}" \
    --mode live \
    --no-start

  cat > "${CHROOT_DIR}/usr/local/bin/aether-live-ready-check" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
mkdir -p /run/aetheros
ok=0
for _ in $(seq 1 30); do
  if curl -sf --max-time 2 http://127.0.0.1:8011/healthz >/dev/null 2>&1; then
    ok=1
    break
  fi
  sleep 1
done
ts="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
if [[ "${ok}" -eq 1 ]]; then
  printf '{"ready":true,"timestamp":"%s","api":"http://127.0.0.1:8011"}\n' "${ts}" > /run/aetheros/live-ready.json
  msg="AETHEROS_LIVE_READY api=ok ts=${ts}"
else
  printf '{"ready":false,"timestamp":"%s","api":"http://127.0.0.1:8011"}\n' "${ts}" > /run/aetheros/live-ready.json
  msg="AETHEROS_LIVE_DEGRADED api=timeout ts=${ts}"
fi
echo "${msg}"
if [[ -w /dev/ttyS0 ]]; then
  echo "${msg}" > /dev/ttyS0 2>/dev/null || true
fi
EOF
  chmod 0755 "${CHROOT_DIR}/usr/local/bin/aether-live-ready-check"

  cat > "${CHROOT_DIR}/etc/systemd/system/aether-live-ready.service" <<'EOF'
[Unit]
Description=AetherOS Live Ready Probe
After=multi-user.target aether-api.service
Wants=aether-api.service

[Service]
Type=oneshot
ExecStart=/usr/local/bin/aether-live-ready-check
RemainAfterExit=yes
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
EOF

  local enable_units=(
    aether-bootstrap.service
    aether-supervisor.service
    aether-orchestrator.service
    aether-executor.service
    aether-vector-memory.service
    aether-memory-curator.service
    aether-selfheal.service
    aether-resource.service
    aether-api.service
    aether-meta.service
    aether-models.service
    aether-live-ready.service
  )
  chroot "${CHROOT_DIR}" systemctl enable "${enable_units[@]}"
  chroot "${CHROOT_DIR}" systemctl disable aether-snapshot.timer 2>/dev/null || true

  mkdir -p \
    "${CHROOT_DIR}/var/lib/aetheros/sqlite" \
    "${CHROOT_DIR}/var/lib/aetheros/chroma" \
    "${CHROOT_DIR}/var/lib/aetheros/graph" \
    "${CHROOT_DIR}/var/lib/aetheros/models" \
    "${CHROOT_DIR}/var/lib/aetheros/snapshots" \
    "${CHROOT_DIR}/var/lib/aetheros/captures" \
    "${CHROOT_DIR}/var/lib/aetheros/voice" \
    "${CHROOT_DIR}/var/lib/aetheros/meta/jobs" \
    "${CHROOT_DIR}/var/lib/aetheros/meta/runs" \
    "${CHROOT_DIR}/var/lib/aetheros/reports" \
    "${CHROOT_DIR}/var/log/aetheros"
  chroot "${CHROOT_DIR}" chown -R "${LIVE_USER}:${LIVE_USER}" /opt/aetheros /var/lib/aetheros /var/log/aetheros
}

finalize_rootfs() {
  log_step "6/9 Finalizing rootfs, initramfs, and provenance manifest"
  local kver
  kver="$(find "${CHROOT_DIR}/lib/modules" -mindepth 1 -maxdepth 1 -type d -printf '%f\n' | sort -V | tail -n 1)"
  if [[ -z "${kver}" ]]; then
    echo "[ERROR] No Linux kernel modules directory found in chroot."
    exit 1
  fi

  chroot "${CHROOT_DIR}" update-initramfs -u -k "${kver}" || chroot "${CHROOT_DIR}" update-initramfs -c -k "${kver}"

  local vmlinuz="${CHROOT_DIR}/boot/vmlinuz-${kver}"
  local initrd="${CHROOT_DIR}/boot/initrd.img-${kver}"
  if [[ ! -f "${vmlinuz}" || ! -f "${initrd}" ]]; then
    echo "[ERROR] Missing kernel (${vmlinuz}) or initrd (${initrd})."
    exit 1
  fi

  local initrd_listing
  initrd_listing="$(chroot "${CHROOT_DIR}" lsinitramfs "/boot/initrd.img-${kver}")"
  if ! grep -Fxq 'scripts/live' <<<"${initrd_listing}"; then
    echo "[ERROR] live-boot script 'scripts/live' missing from initramfs!"
    exit 1
  fi
  echo "[OK] Verified kernel ${kver} and live-boot initramfs."

  cp "${vmlinuz}" "${ISO_STAGE}/live/vmlinuz"
  cp "${initrd}" "${ISO_STAGE}/live/initrd.img"

  BUILD_TS="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  cat > "${CHROOT_DIR}/etc/aetheros/build-manifest.json" <<EOF
{
  "name": "AetherOS",
  "version": "${VERSION}",
  "commit": "${GIT_COMMIT}",
  "profile": "${PROFILE}",
  "base_distribution": "debian-${SUITE}",
  "architecture": "${ARCH}",
  "kernel": "${kver}",
  "secure_boot": "debian-shim-signed",
  "vector_backend": "sqlite",
  "live_user": "${LIVE_USER}",
  "build_timestamp": "${BUILD_TS}"
}
EOF
  cp "${CHROOT_DIR}/etc/aetheros/build-manifest.json" "${ISO_STAGE}/AETHEROS_MANIFEST.json"

  rm -f "${CHROOT_DIR}/usr/sbin/policy-rc.d"
  : > "${CHROOT_DIR}/etc/machine-id"
  rm -f "${CHROOT_DIR}/var/lib/dbus/machine-id"

  chroot "${CHROOT_DIR}" apt-get clean
  rm -rf "${CHROOT_DIR}/var/lib/apt/lists/"* "${CHROOT_DIR}/tmp/"* "${CHROOT_DIR}/var/tmp/"* "${CHROOT_DIR}/root/.cache"

  unmount_chroot
}

pack_squashfs() {
  log_step "7/9 Packing live/filesystem.squashfs"
  local comp_args=("-comp" "xz" "-b" "1M")
  local kcfg
  kcfg="$(ls "${CHROOT_DIR}"/boot/config-* 2>/dev/null | sort -V | tail -n 1 || true)"
  if [[ -n "${kcfg}" ]] && grep -q "^CONFIG_SQUASHFS_ZSTD=y" "${kcfg}"; then
    comp_args=("-comp" "zstd" "-Xcompression-level" "15" "-b" "1M")
    echo "[INFO] Kernel supports ZSTD squashfs; using zstd compression."
  else
    echo "[INFO] Using xz squashfs compression."
  fi

  mksquashfs "${CHROOT_DIR}" "${ISO_STAGE}/live/filesystem.squashfs" \
    "${comp_args[@]}" \
    -noappend \
    -e boot
}

build_hybrid_iso() {
  log_step "8/9 Assembling hybrid UEFI + Legacy BIOS bootable USB ISO"

  cat > "${ISO_STAGE}/boot/grub/grub.cfg" <<EOF
serial --unit=0 --speed=115200
terminal_input console serial
terminal_output console serial
set default=0
set timeout=3

menuentry "AetherOS Live ${VERSION} (Default - Ephemeral RAM)" {
    linux /live/vmlinuz boot=live components quiet console=ttyS0,115200n8 console=tty0
    initrd /live/initrd.img
}

menuentry "AetherOS Live ${VERSION} (Persistent USB Storage)" {
    linux /live/vmlinuz boot=live components persistence quiet console=ttyS0,115200n8 console=tty0
    initrd /live/initrd.img
}

menuentry "AetherOS Live ${VERSION} (Copy to RAM - Ejectable USB)" {
    linux /live/vmlinuz boot=live components toram quiet console=ttyS0,115200n8 console=tty0
    initrd /live/initrd.img
}

menuentry "AetherOS Live ${VERSION} (Safe Graphics / nomodeset)" {
    linux /live/vmlinuz boot=live components nomodeset console=ttyS0,115200n8 console=tty0
    initrd /live/initrd.img
}

menuentry "AetherOS Live ${VERSION} (Verbose Diagnostics / Serial)" {
    linux /live/vmlinuz boot=live components console=ttyS0,115200n8 console=tty0
    initrd /live/initrd.img
}
EOF

  mkdir -p "${ISO_STAGE}/.disk"
  echo "AetherOS Live ${VERSION} (${ARCH})" > "${ISO_STAGE}/.disk/info"

  local shim_efi="${CHROOT_DIR}/usr/lib/shim/shimx64.efi.signed"
  local mm_efi="${CHROOT_DIR}/usr/lib/shim/mmx64.efi.signed"
  local grub_efi="${CHROOT_DIR}/usr/lib/grub/x86_64-efi-signed/gcdx64.efi.signed"
  if [[ ! -f "${shim_efi}" || ! -f "${grub_efi}" ]]; then
    echo "[ERROR] Missing Debian Secure Boot EFI binaries (${shim_efi} or ${grub_efi})."
    exit 1
  fi

  cat > "${BOOT_TMP}/efi-grub.cfg" <<'EOF'
search --no-floppy --set=root --file /.disk/info
configfile ($root)/boot/grub/grub.cfg
EOF

  cp "${shim_efi}" "${ISO_STAGE}/EFI/BOOT/BOOTX64.EFI"
  cp "${grub_efi}" "${ISO_STAGE}/EFI/BOOT/grubx64.efi"
  if [[ -f "${mm_efi}" ]]; then
    cp "${mm_efi}" "${ISO_STAGE}/EFI/BOOT/mmx64.efi"
  fi
  cp "${BOOT_TMP}/efi-grub.cfg" "${ISO_STAGE}/EFI/BOOT/grub.cfg"

  local efi_img="${BOOT_TMP}/efiboot.img"
  dd if=/dev/zero of="${efi_img}" bs=1M count=16 status=none
  mkfs.vfat -F 16 -n "AETHER_EFI" "${efi_img}" >/dev/null
  mmd -i "${efi_img}" ::/EFI ::/EFI/BOOT
  mcopy -i "${efi_img}" "${shim_efi}" ::/EFI/BOOT/BOOTX64.EFI
  mcopy -i "${efi_img}" "${grub_efi}" ::/EFI/BOOT/grubx64.efi
  if [[ -f "${mm_efi}" ]]; then
    mcopy -i "${efi_img}" "${mm_efi}" ::/EFI/BOOT/mmx64.efi
  fi
  mcopy -i "${efi_img}" "${BOOT_TMP}/efi-grub.cfg" ::/EFI/BOOT/grub.cfg

  cat > "${BOOT_TMP}/embed.cfg" <<'EOF'
search --no-floppy --set=root --file /live/vmlinuz
configfile ($root)/boot/grub/grub.cfg
EOF

  grub-mkstandalone \
    --format=i386-pc \
    --output="${BOOT_TMP}/core.img" \
    --install-modules="linux normal iso9660 biosdisk memdisk search search_fs_file tar ls configfile serial terminal terminfo at_keyboard vga_text all_video echo test part_msdos part_gpt fat ext2" \
    --modules="linux normal iso9660 biosdisk search search_fs_file configfile serial terminal" \
    --locales="" \
    --fonts="" \
    "boot/grub/grub.cfg=${BOOT_TMP}/embed.cfg"

  cat /usr/lib/grub/i386-pc/cdboot.img "${BOOT_TMP}/core.img" > "${ISO_STAGE}/boot/grub/bios.img"

  rm -f "${ISO_PATH}"
  xorriso -as mkisofs \
    -iso-level 3 \
    -full-iso9660-filenames \
    -volid "${VOLID}" \
    --grub2-mbr /usr/lib/grub/i386-pc/boot_hybrid.img \
    -eltorito-boot boot/grub/bios.img \
    -no-emul-boot \
    -boot-load-size 4 \
    -boot-info-table \
    --grub2-boot-info \
    -eltorito-catalog boot/grub/boot.cat \
    -eltorito-alt-boot \
    -e --interval:appended_partition_2:all:: \
    -no-emul-boot \
    -append_partition 2 0xef "${efi_img}" \
    -isohybrid-gpt-basdat \
    -output "${ISO_PATH}" \
    "${ISO_STAGE}"
}

emit_provenance() {
  log_step "9/9 Writing SHA-256 checksums and provenance manifest"
  local iso_size iso_sha
  iso_size="$(stat -c '%s' "${ISO_PATH}")"
  iso_sha="$(sha256sum "${ISO_PATH}" | awk '{print $1}')"

  (cd "${OUTPUT_DIR}" && sha256sum "${ISO_NAME}") > "${SHA_PATH}"

  python3 - "${ISO_STAGE}/AETHEROS_MANIFEST.json" "${MANIFEST_PATH}" "${ISO_NAME}" "${iso_size}" "${iso_sha}" <<'PY'
import json
import sys
from pathlib import Path

base = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
base["iso_file"] = sys.argv[3]
base["iso_size_bytes"] = int(sys.argv[4])
base["iso_sha256"] = sys.argv[5]
Path(sys.argv[2]).write_text(json.dumps(base, indent=2) + "\n", encoding="utf-8")
PY

  echo "[OK] Built: ${ISO_PATH}"
  echo "[OK] Size : ${iso_size} bytes"
  echo "[OK] SHA256: ${iso_sha}"
  echo "[OK] Manifest: ${MANIFEST_PATH}"
  if [[ "${iso_size}" -gt 2147483648 ]]; then
    echo "[ERROR] ISO is ${iso_size} bytes, which exceeds GitHub's 2 GiB release-asset limit."
    exit 1
  fi
  xorriso -indev "${ISO_PATH}" -report_el_torito plain -report_system_area plain

  # Allow the unprivileged QEMU verifier to write logs/reports next to the ISO.
  if [[ -n "${SUDO_USER:-}" && "${SUDO_USER}" != "root" ]]; then
    chown -R "${SUDO_USER}:${SUDO_USER}" "${OUTPUT_DIR}"
  fi
}

main() {
  preflight_check
  bootstrap_rootfs
  install_packages
  configure_live_os
  install_aetheros_payload
  finalize_rootfs
  pack_squashfs
  build_hybrid_iso
  emit_provenance
}

main "$@"
