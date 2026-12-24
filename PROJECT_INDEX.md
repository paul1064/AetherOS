# AetherOS Project Index

## Core entrypoints

- `install.sh`: one-command local install
- `bin/aether`: unified CLI
- `bin/aether-up`: start full stack
- `bin/aether-down`: stop full stack
- `bin/aether-recover`: recover and export report
- `bin/aether-status`: local state summary
- `bin/aether-operator`: TUI operator console
- `bin/aether-desk`: Aether Desk
- `bin/aether-web-desk`: Chromium launcher for the offline web desk
- `bin/aether-live-login`: graphical TTY1 login with text-hub fallback
- `bin/aether-session`: Wayland session with pixman fallback

## Runtime services

- `systemd/aether-bootstrap.service`
- `systemd/aether-supervisor.service`
- `systemd/aether-orchestrator.service`
- `systemd/aether-executor.service`
- `systemd/aether-vector-memory.service`
- `systemd/aether-memory-curator.service`
- `systemd/aether-selfheal.service`
- `systemd/aether-resource.service`
- `systemd/aether-api.service`
- `systemd/aether-meta.service`
- `systemd/aether-models.service`

## Important configs

- `config/aether.yaml`
- `config/policy.yaml`
- `config/models.yaml`
- `desktop/hypr/hyprland.conf`
- `desktop/session/aetheros.desktop`

## Installer flow

1. `bootstrap/prepare-base.sh`
2. `bootstrap/firstboot.sh`
3. `install/install-aetheros.sh`
4. `install/install-desktop-session.sh`

## Live USB ISO & Atlas-inspired tools

- `iso/build-iso.sh`: build reproducible hybrid UEFI + Legacy BIOS Live USB ISO
- `iso/verify-iso-qemu.sh`: headless QEMU UEFI & BIOS boot verification
- `bin/aether-live-hub`: interactive TTY1 hub launcher
- `bin/aether-live-setup`: opt-in online extras installer
- `bin/aether-tweaks`: reversible system profile, privacy, and persistence audit
- `install/install-systemd-units.sh`: portable systemd unit renderer
- `docs/LIVE_ISO.md`: Live USB guide, flashing instructions, and verification matrix

## Operations

- Health: `bin/aether verify --strict`
- Report: `bin/aether report --redact`
- Models: `bin/aether models --list`
- Governance: `bin/aether governance --profiles`
- Memory: `bin/aether memory --entities`
