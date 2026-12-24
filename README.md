# AetherOS

> **Status: Alpha / Prototype — do not install on production machines without a backup.**
> The container subagent (`containers/subagent-base`) is still a base scaffold. Core live-mode behavior, API endpoints, and scripts are covered by `pytest` (`tests/`) and verified end-to-end in QEMU across `uefi-secureboot`, `uefi`, and `bios` boot modes.

**Local-First Agentic Linux OS Layer & Bootable Live USB ISO**

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)

AetherOS transforms Linux into an AI-native operating environment with autonomous agents, self-healing, semantic memory, and capability-based governance—accessible via Aether Desk, a unified CLI, REST API, or terminal UI.

Inspired by [Atlas-OS](https://github.com/Atlas-OS/Atlas), the live USB image prioritizes minimalism, reversible tweaks, transparent health audits, and verifiable build provenance.

## 💿 Bootable Live USB ISO (Quick Start)

AetherOS ships a reproducible, hybrid **UEFI (Secure Boot via Debian signed shim) + Legacy BIOS** Live USB image built on Debian 12 (`bookworm`, `amd64`).

- **Secure Boot ready:** uses Debian's Microsoft-UEFI-CA-signed chain (`shimx64.efi.signed` → `gcdx64.efi.signed` → signed `linux-image-amd64`), so laptops with locked BIOS settings can boot directly without disabling Secure Boot.
- **Offline-capable live mode:** read-only OS payload in `/opt/aetheros` separated from writable state in `/var/lib/aetheros`, `/run/aetheros`, and `/var/log/aetheros`, with a built-in SQLite vector store and deterministic offline fallback planner.
- **Live credentials:** `aether` / `aether` (passwordless `sudo`). The graphical ISO autologins TTY1 into the Wayland session and opens the web desk in Chromium; if graphics fail, TTY1 falls back to `aether-live-hub`.
- **Aether Desk:** Chromium app window at `http://127.0.0.1:8011/` with command palette `Ctrl+Shift+P`. Reopen with `Super+P`. Terminal desk: `bin/aether desk`.
- **Optional Gemini builds:** paste a free key from `https://aistudio.google.com/apikey` into the desk. Without a key the live desk stays offline. Connect Wi-Fi first with `nmtui` in a terminal (`Super+Return`).

```bash
# Build the hybrid Live USB ISO (Debian 12 amd64)
sudo bash iso/build-iso.sh --profile desktop --output dist

# Verify UEFI Secure Boot (Microsoft CA), standard UEFI, and Legacy BIOS in QEMU
bash iso/verify-iso-qemu.sh dist/aetheros-live-0.13.0.0.1-amd64.iso --mode all

# Flash to USB (check /dev/sdX with lsblk first — all data on the drive is erased)
sudo dd if=dist/aetheros-live-0.13.0.0.1-amd64.iso of=/dev/sdX bs=4M status=progress conv=fsync
```

See [`docs/LIVE_ISO.md`](docs/LIVE_ISO.md) for checksum verification, Windows flashing tools (Rufus DD mode, BalenaEtcher, Ventoy), optional USB persistence, and opt-in online extras (`aether setup`).

You can also build and QEMU-verify `minimal` or `desktop` ISOs via **Actions → `Build Bootable Live ISO`** (`.github/workflows/iso.yml`). Pull requests that touch the ISO, desktop session, or related launchers, and `v*` tags, build the graphical `desktop` profile. Tag builds attach `aetheros-live-<version>-amd64.iso`, `SHA256SUMS`, the manifest, and the QEMU report to the GitHub Release.

## 🌟 Key Features

- **🤖 Multi-Agent Architecture**: Orchestrator, Executor, Meta Agent, Vector Memory, Memory Curator, Self-Heal, Resource, and Supervisor services
- **🧠 Semantic Memory**: SQLite structured state + optional ChromaDB (with built-in SQLite vector fallback) + JSON knowledge graph
- **🔒 Governance & Audit**: Deny-by-default capability profiles with explicit approval flow and audit logging
- **♻️ Self-Healing**: Service health monitoring and bounded recovery (observe-only in live mode)
- **📊 Resource Intelligence**: Periodic CPU, memory, and load sampling with pressure events
- **🧰 Atlas-Inspired Live Tools**: `aether tweaks` (reversible profiles & privacy/persistence audit), `aether report --redact`, `aether verify --strict`, and `aether-live-hub`
- **🎯 Optional Local LLM, Gemini & Containers**: Opt-in Ollama, a user-supplied Gemini API key in the web desk, and rootless Podman (`aether setup`)
- **🖥️ Wayland Desktop**: Sway session with Chromium web desk, software-renderer fallback, and Hyprland config for host installs

## 🏗️ Architecture Overview

```
┌─────────────────────────────────────────────────────────────┐
│                    Interface Layer                          │
│  Live Hub │ Operator TUI │ Web Dashboard │ CLI │ REST API   │
└─────────────────────────────────────────────────────────────┘
                              │
┌─────────────────────────────────────────────────────────────┐
│                    Control Layer                            │
│  Supervisor │ Orchestrator │ Executor │ Meta Agent          │
│  Governance │ Self-Heal    │ Resource │ API Server          │
└─────────────────────────────────────────────────────────────┘
                              │
┌─────────────────────────────────────────────────────────────┐
│                    Memory Layer                             │
│  SQLite (structured + vector fallback) │ ChromaDB │ Graph   │
└─────────────────────────────────────────────────────────────┘
                              │
┌─────────────────────────────────────────────────────────────┐
│                    Host / Live Layer                        │
│  systemd │ Optional Ollama/Podman │ Btrfs │ Hyprland/Sway   │
└─────────────────────────────────────────────────────────────┘
```

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for detailed architecture documentation.

## 🚀 Host Installation

```bash
# Full system installation on Ubuntu 24.04 / Debian 12
sudo bash install.sh

# Or step-by-step installation
sudo bash bootstrap/prepare-base.sh
sudo bash bootstrap/firstboot.sh

# Render portable systemd units directly (supports --root, --user, --mode live|host)
sudo bash install/install-systemd-units.sh --root /opt/aetheros --user aether --mode host
```

### Starting the Stack

```bash
sudo bin/aether up
bin/aether status
bin/aether operator
```

### Essential Commands

| Command | Description |
|---------|-------------|
| `bin/aether status` | System health and agent state summary |
| `bin/aether verify --strict` | Strict smoke check for core units, API, and state files (exits `1` if unhealthy) |
| `bin/aether report --redact` | Export JSON diagnostic bundle with user/host/secret redaction |
| `bin/aether recover` | Verify, restart stack, and export diagnostic report |
| `bin/aether tweaks --status` | Inspect live mode, sysctl profile, privacy posture, and persistence |
| `bin/aether hub` | Open interactive live USB hub menu |
| `bin/aether desk` | Open Aether Desk |
| `bin/aether setup --help` | Opt-in online setup for Ollama, Podman, Sway desktop, and ChromaDB |
| `bin/aether shell "<prompt>"` | Submit request to the natural-language policy shell |
| `bin/aether models --list` | List configured local LLM models |
| `bin/aether models --pull <model>` | Download a model via Ollama |
| `bin/aether governance --profiles` | Inspect capability profiles |
| `bin/aether governance --audit` | Inspect command execution audit log |
| `bin/aether memory --search "<query>"` | Query curated long-term memory |
| `bin/aether meta --submit --name <job> --prompt "<text>"` | Submit a meta-agent job |

## 📁 Project Structure

```
AetherOS/
├── bin/                    # Unified CLI (aether), service launchers, and live tools
├── lib/                    # Core runtime (aether_core.py), FastAPI app & dashboard, API client
├── agents/
│   ├── memory/             # memory_agent.py, memory_curator.py, vector_memory_agent.py
│   └── meta/               # meta_agent.py (Podman or local live fallback)
├── config/                 # aether.yaml, policy.yaml, models.yaml
├── systemd/                # Portable systemd service & timer units (/opt/aetheros)
├── bootstrap/              # Host base provisioning & firstboot scripts
├── install/                # Disk/Btrfs helpers, desktop session & systemd unit installers
├── iso/                    # Hybrid Secure Boot Live USB ISO builder & QEMU test harness
├── containers/             # Podman Containerfiles & base subagent scaffold
├── desktop/                # Hyprland/Waybar configs & Wayland session entry
├── requirements/           # core.txt, live.txt (lean ISO), dev.txt
├── tests/                  # pytest unit, API, agent, and script syntax tests
├── .env.example            # Environment variable overrides for live/host separation
└── docs/
    ├── LIVE_ISO.md
    ├── ARCHITECTURE.md
    ├── RUNBOOK.md
    └── DEPLOYMENT_CHECKLIST.md
```

## 🔧 Configuration

```bash
# Create local .env from template
bin/aether env

# Edit main configuration
nano config/aether.yaml
```

- **`config/aether.yaml`**: Core runtime settings, paths, API bind (`127.0.0.1:8011`), offline fallback
- **`config/policy.yaml`**: Deny-by-default governance rules, source mappings, capability profiles
- **`config/models.yaml`**: Ollama model registry with role assignments and pull policies
- **`.env.example`**: Override `AETHER_MODE`, `AETHER_DATA_DIR`, `AETHER_RUNTIME_DIR`, `AETHER_LOG_DIR`, and `AETHER_VECTOR_BACKEND`

## 🖥️ Desktop Integration

```bash
# Install Wayland session entry (uses Hyprland, falls back to sway if installed)
sudo bash install/install-desktop-session.sh

# Or on the minimal Live USB ISO (online):
sudo aether setup --install-desktop
aether-session
aether-web-desk
```

Configuration lives in `desktop/hypr/` and `desktop/waybar/`.

## 📦 Deployment Options

### Targeted Installation
```bash
sudo bash install/install-aetheros.sh --root-mount /mnt/aether-target
```

### Container-Only Mode
```bash
podman build -t aether-memory -f containers/memory-service/Containerfile .
```

See [`docs/DEPLOYMENT_CHECKLIST.md`](docs/DEPLOYMENT_CHECKLIST.md) for production deployment guidance.

## 📚 Documentation

| Document | Description |
|----------|-------------|
| [`docs/LIVE_ISO.md`](docs/LIVE_ISO.md) | Bootable hybrid Secure Boot Live USB ISO build, flashing, persistence, and verification |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | System architecture and component interactions |
| [`docs/RUNBOOK.md`](docs/RUNBOOK.md) | Operational procedures and troubleshooting |
| [`docs/DEPLOYMENT_CHECKLIST.md`](docs/DEPLOYMENT_CHECKLIST.md) | Host deployment validation |
| [`PROJECT_INDEX.md`](PROJECT_INDEX.md) | Complete entrypoint reference |

## 🧪 Development

```bash
# Install dependencies (use live.txt for lean mode without ChromaDB)
pip install -r requirements/core.txt
pip install -r requirements/dev.txt

# Run tests, formatting, linting, and type checks
pytest
black --check lib/ agents/
isort --check-only lib/ agents/
flake8 lib/ agents/ --max-line-length=100 --extend-ignore=E203
mypy lib/ agents/ --ignore-missing-imports
```

## 📄 License

MIT License — See [`LICENSE`](LICENSE) for details.

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## 📬 Support

- **Issues**: GitHub Issues tab
- **Documentation**: `docs/` directory
- **Quick Help**: `bin/aether --help`
