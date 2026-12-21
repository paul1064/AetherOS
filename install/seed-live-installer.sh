#!/usr/bin/env bash
# MIT License

set -euo pipefail

SCRIPT_PATH="$(readlink -f -- "${BASH_SOURCE[0]}" 2>/dev/null || printf '%s' "${BASH_SOURCE[0]}")"
SCRIPT_DIR="$(cd -- "$(dirname -- "${SCRIPT_PATH}")" && pwd)"
PROJECT_ROOT="$(cd -- "${SCRIPT_DIR}/.." && pwd)"

mkdir -p /usr/local/bin
ln -sf "${PROJECT_ROOT}/install/install-aetheros.sh" /usr/local/bin/aetheros-install
chmod +x "${PROJECT_ROOT}/install/install-aetheros.sh"

cat <<'EOF'
AetherOS live installer seeded.
Run:
  sudo aetheros-install --root-mount /mnt/aether-target
or
  sudo aetheros-install --disk /dev/nvme0n1 --partition --root-mount /mnt/aether-target
EOF
