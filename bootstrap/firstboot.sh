#!/usr/bin/env bash
# MIT License

set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
AETHER_ROOT="$(cd -- "${SCRIPT_DIR}/.." && pwd)"
AETHER_USER="${SUDO_USER:-aether}"
VENV_PATH="${AETHER_ROOT}/.venv"

if [[ "${EUID}" -ne 0 ]]; then
  echo "[ERROR] Run as root"
  exit 1
fi

mkdir -p \
  "${AETHER_ROOT}/requirements" \
  "${AETHER_ROOT}/lib" \
  "${AETHER_ROOT}/agents/memory" \
  "${AETHER_ROOT}/agents/meta" \
  "${AETHER_ROOT}/containers/memory-service" \
  "${AETHER_ROOT}/containers/subagent-base" \
  "${AETHER_ROOT}/systemd" \
  "${AETHER_ROOT}/desktop/hypr" \
  "${AETHER_ROOT}/desktop/waybar" \
  "${AETHER_ROOT}/desktop/session" \
  "${AETHER_ROOT}/data/captures" \
  "${AETHER_ROOT}/data/voice" \
  "${AETHER_ROOT}/data/meta/jobs" \
  "${AETHER_ROOT}/data/meta/runs" \
  "${AETHER_ROOT}/data/reports"

python3 -m venv "${VENV_PATH}"
"${VENV_PATH}/bin/pip" install --upgrade pip setuptools wheel
"${VENV_PATH}/bin/pip" install -r "${AETHER_ROOT}/requirements/core.txt"

mkdir -p /usr/share/wayland-sessions
cp "${AETHER_ROOT}/desktop/session/aetheros.desktop" /usr/share/wayland-sessions/aetheros.desktop
chown -R "${AETHER_USER}:${AETHER_USER}" "${AETHER_ROOT}"

bash "${AETHER_ROOT}/install/install-systemd-units.sh" \
  --root "${AETHER_ROOT}" \
  --user "${AETHER_USER}" \
  --mode "${AETHER_MODE:-host}"

echo "[INFO] AetherOS runtime installed from ${AETHER_ROOT}."
