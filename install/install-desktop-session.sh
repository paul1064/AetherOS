#!/usr/bin/env bash
# MIT License

set -euo pipefail

SCRIPT_PATH="$(readlink -f -- "${BASH_SOURCE[0]}" 2>/dev/null || printf '%s' "${BASH_SOURCE[0]}")"
SCRIPT_DIR="$(cd -- "$(dirname -- "${SCRIPT_PATH}")" && pwd)"
PROJECT_ROOT="$(cd -- "${SCRIPT_DIR}/.." && pwd)"

if [[ "${EUID}" -ne 0 ]]; then
  echo "[ERROR] Run as root"
  exit 1
fi

TARGET_USER="${AETHER_USER:-${SUDO_USER:-aether}}"

mkdir -p /usr/share/wayland-sessions /etc/aetheros /etc/xdg/waybar

cp "${PROJECT_ROOT}/desktop/session/aetheros.desktop" /usr/share/wayland-sessions/aetheros.desktop
chmod 0644 /usr/share/wayland-sessions/aetheros.desktop

if [[ -f "${PROJECT_ROOT}/desktop/sway/config" ]]; then
  cp "${PROJECT_ROOT}/desktop/sway/config" /etc/aetheros/sway.conf
  chmod 0644 /etc/aetheros/sway.conf
fi

if [[ -f "${PROJECT_ROOT}/desktop/waybar/config-sway.jsonc" ]]; then
  cp "${PROJECT_ROOT}/desktop/waybar/config-sway.jsonc" /etc/xdg/waybar/config
  chmod 0644 /etc/xdg/waybar/config
fi

if [[ -f "${PROJECT_ROOT}/desktop/waybar/style.css" ]]; then
  cp "${PROJECT_ROOT}/desktop/waybar/style.css" /etc/xdg/waybar/style.css
  chmod 0644 /etc/xdg/waybar/style.css
fi

if id -u "${TARGET_USER}" >/dev/null 2>&1; then
  for grp in _seatd video input render; do
    if getent group "${grp}" >/dev/null 2>&1; then
      usermod -aG "${grp}" "${TARGET_USER}" 2>/dev/null || true
    fi
  done
fi

if command -v systemctl >/dev/null 2>&1 && systemctl list-unit-files seatd.service >/dev/null 2>&1; then
  systemctl enable seatd.service 2>/dev/null || true
  if [[ ! -f /usr/sbin/policy-rc.d ]]; then
    systemctl start seatd.service 2>/dev/null || true
  fi
fi

echo "[INFO] Installed AetherOS Wayland session, Sway config (/etc/aetheros/sway.conf), and Waybar config (/etc/xdg/waybar/config)"
