#!/usr/bin/env bash
# MIT License

set -euo pipefail

SCRIPT_PATH="$(readlink -f -- "${BASH_SOURCE[0]}" 2>/dev/null || printf '%s' "${BASH_SOURCE[0]}")"
SCRIPT_DIR="$(cd -- "$(dirname -- "${SCRIPT_PATH}")" && pwd)"
DEFAULT_ROOT="/opt/aetheros"
AETHER_ROOT="${DEFAULT_ROOT}"
AETHER_USER="aether"
AETHER_GROUP=""
AETHER_MODE="host"
DEST_ETC="/etc"
NO_START=0
SOURCE_SYSTEMD=""

usage() {
  cat <<'EOF'
usage: install-systemd-units.sh [options]

Renders portable AetherOS systemd unit files, tmpfiles rules, and /etc/aetheros/aether.env.

Options:
  --root <dir>     Installed AetherOS directory (default: /opt/aetheros)
  --user <user>    Service user (default: aether)
  --group <group>  Service group (default: same as --user)
  --mode <mode>    Runtime mode: live or host (default: host)
  --dest <etc>     Target etc directory prefix (default: /etc)
  --source <dir>   Source directory containing systemd/*.service
  --no-start       Do not run systemctl daemon-reload/enable/restart (for chroot builds)
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --root)
      AETHER_ROOT="$2"
      shift 2
      ;;
    --user)
      AETHER_USER="$2"
      shift 2
      ;;
    --group)
      AETHER_GROUP="$2"
      shift 2
      ;;
    --mode)
      AETHER_MODE="$2"
      shift 2
      ;;
    --dest)
      DEST_ETC="$2"
      shift 2
      ;;
    --source)
      SOURCE_SYSTEMD="$2"
      shift 2
      ;;
    --no-start)
      NO_START=1
      shift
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

if [[ -z "${AETHER_GROUP}" ]]; then
  AETHER_GROUP="${AETHER_USER}"
fi

if [[ "${AETHER_MODE}" != "live" && "${AETHER_MODE}" != "host" ]]; then
  echo "[ERROR] --mode must be 'live' or 'host'"
  exit 1
fi

if [[ -z "${SOURCE_SYSTEMD}" ]]; then
  SOURCE_SYSTEMD="$(cd -- "${SCRIPT_DIR}/.." && pwd)/systemd"
fi

if [[ ! -d "${SOURCE_SYSTEMD}" ]]; then
  echo "[ERROR] Systemd source directory not found: ${SOURCE_SYSTEMD}"
  exit 1
fi

UNIT_DEST="${DEST_ETC}/systemd/system"
ENV_DIR="${DEST_ETC}/aetheros"
TMPFILES_DIR="${DEST_ETC}/tmpfiles.d"

mkdir -p "${UNIT_DEST}" "${ENV_DIR}" "${TMPFILES_DIR}"

for unit_file in "${SOURCE_SYSTEMD}"/*.service "${SOURCE_SYSTEMD}"/*.timer; do
  [[ -e "${unit_file}" ]] || continue
  base_name="$(basename "${unit_file}")"
  sed \
    -e "s|/opt/aetheros|${AETHER_ROOT}|g" \
    -e "s|^User=.*|User=${AETHER_USER}|g" \
    -e "s|^Group=.*|Group=${AETHER_GROUP}|g" \
    "${unit_file}" > "${UNIT_DEST}/${base_name}"
  chmod 0644 "${UNIT_DEST}/${base_name}"
done

if [[ "${AETHER_MODE}" == "live" ]]; then
  VECTOR_BACKEND="sqlite"
  DATA_DIR="/var/lib/aetheros"
  RUNTIME_DIR="/run/aetheros"
  LOG_DIR="/var/log/aetheros"
else
  VECTOR_BACKEND="auto"
  DATA_DIR="${AETHER_ROOT}/data"
  RUNTIME_DIR="${AETHER_ROOT}/runtime"
  LOG_DIR="${AETHER_ROOT}/runtime/logs"
fi

cat > "${ENV_DIR}/aether.env" <<EOF
AETHER_ROOT=${AETHER_ROOT}
AETHER_USER=${AETHER_USER}
AETHER_MODE=${AETHER_MODE}
AETHER_DATA_DIR=${DATA_DIR}
AETHER_RUNTIME_DIR=${RUNTIME_DIR}
AETHER_LOG_DIR=${LOG_DIR}
AETHER_VECTOR_BACKEND=${VECTOR_BACKEND}
EOF
chmod 0644 "${ENV_DIR}/aether.env"

cat > "${TMPFILES_DIR}/aetheros.conf" <<EOF
d ${DATA_DIR} 0755 ${AETHER_USER} ${AETHER_GROUP} -
d ${DATA_DIR}/sqlite 0755 ${AETHER_USER} ${AETHER_GROUP} -
d ${DATA_DIR}/chroma 0755 ${AETHER_USER} ${AETHER_GROUP} -
d ${DATA_DIR}/graph 0755 ${AETHER_USER} ${AETHER_GROUP} -
d ${DATA_DIR}/models 0755 ${AETHER_USER} ${AETHER_GROUP} -
d ${DATA_DIR}/snapshots 0755 ${AETHER_USER} ${AETHER_GROUP} -
d ${DATA_DIR}/captures 0755 ${AETHER_USER} ${AETHER_GROUP} -
d ${DATA_DIR}/voice 0755 ${AETHER_USER} ${AETHER_GROUP} -
d ${DATA_DIR}/meta 0755 ${AETHER_USER} ${AETHER_GROUP} -
d ${DATA_DIR}/meta/jobs 0755 ${AETHER_USER} ${AETHER_GROUP} -
d ${DATA_DIR}/meta/runs 0755 ${AETHER_USER} ${AETHER_GROUP} -
d ${DATA_DIR}/reports 0755 ${AETHER_USER} ${AETHER_GROUP} -
d ${RUNTIME_DIR} 0755 ${AETHER_USER} ${AETHER_GROUP} -
d ${RUNTIME_DIR}/sockets 0755 ${AETHER_USER} ${AETHER_GROUP} -
d ${RUNTIME_DIR}/state 0755 ${AETHER_USER} ${AETHER_GROUP} -
d ${RUNTIME_DIR}/locks 0755 ${AETHER_USER} ${AETHER_GROUP} -
d ${LOG_DIR} 0755 ${AETHER_USER} ${AETHER_GROUP} -
EOF
chmod 0644 "${TMPFILES_DIR}/aetheros.conf"

if [[ "${NO_START}" -eq 0 ]]; then
  systemd-tmpfiles --create "${TMPFILES_DIR}/aetheros.conf" || true
  systemctl daemon-reload
  CORE_SERVICES=(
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
  )
  systemctl enable "${CORE_SERVICES[@]}"
  for svc in "${CORE_SERVICES[@]}"; do
    systemctl restart "${svc}"
  done
  if [[ "${AETHER_MODE}" != "live" ]]; then
    ROOT_FSTYPE="$(findmnt -n -o FSTYPE / 2>/dev/null || true)"
    if [[ "${ROOT_FSTYPE}" == "btrfs" ]]; then
      systemctl enable --now aether-snapshot.timer
    fi
  fi
fi

echo "[INFO] Installed AetherOS systemd units to ${UNIT_DEST} (root=${AETHER_ROOT}, user=${AETHER_USER}, mode=${AETHER_MODE})"
