# AetherOS Live USB ISO

AetherOS ships a **reproducible, hybrid UEFI + Legacy BIOS bootable Live USB ISO** built from Debian 12 (`bookworm`, `amd64`).
Inspired by [Atlas-OS](https://github.com/Atlas-OS/Atlas), the live image focuses on:

- **Minimalism & transparency**: curated `--no-install-recommends` base without telemetry or unnecessary background timers.
- **Declarative, reversible tweaks**: inspect and switch tuning/privacy posture via `aether tweaks`.
- **Auditable health & provenance**: `aether verify --strict`, redacted diagnostic bundles (`aether report --redact`), `SHA256SUMS`, and `AETHEROS_MANIFEST.json`.
- **Non-destructive live mode**: read-only OS payload in `/opt/aetheros` separated from writable state in `/var/lib/aetheros`, `/run/aetheros`, and `/var/log/aetheros`.

## Credentials

- **User**: `aether`
- **Password**: `aether`
- **Privileges**: passwordless `sudo` enabled inside the live session.

> **Note**: TTY1 autologins directly into `aether-live-hub`. Serial console (`ttyS0`) and SSH provide a standard login prompt.

## Build Profiles

| Profile | Contents | Typical Use |
|---------|----------|-------------|
| `minimal` (default) | Debian 12 base, Linux kernel, NetworkManager, diagnostics, AetherOS core stack (10 services + SQLite vector store + HTTP dashboard on `127.0.0.1:8011`) | Fast USB boot, servers, recovery, QEMU/CI verification |
| `desktop` | Everything in `minimal` plus Sway, Waybar, Foot, Fuzzel, `seatd` | Lightweight Wayland workstation session (`aether-session`) |

Build locally on Ubuntu 24.04 / Debian 12:

```bash
sudo apt-get update && sudo apt-get install -y \
  debootstrap debian-archive-keyring squashfs-tools xorriso \
  grub-pc-bin grub-efi-amd64-bin grub-common mtools dosfstools \
  ovmf qemu-system-x86

sudo bash iso/build-iso.sh --profile minimal --output dist
```

Verify the resulting ISO inside QEMU (both UEFI OVMF USB-stick simulation and Legacy BIOS disk boot):

```bash
bash iso/verify-iso-qemu.sh dist/aetheros-live-0.13.0-amd64.iso --mode both
```

## Flashing to a USB Stick

Always verify the checksum first:

```bash
cd dist && sha256sum -c SHA256SUMS
```

### Linux (`dd`)

Replace `/dev/sdX` with your USB drive (check with `lsblk` — **all data on that drive will be erased**):

```bash
sudo dd if=aetheros-live-0.13.0-amd64.iso of=/dev/sdX bs=4M status=progress conv=fsync
sync
```

### Windows

- **Rufus**: select the ISO and write in **DD Image mode** (recommended for hybrid MBR/GPT live ISOs).
- **BalenaEtcher**: select the ISO, choose the USB stick, and flash directly.
- **Ventoy**: copy `aetheros-live-0.13.0-amd64.iso` onto your Ventoy USB partition.

### UEFI & Secure Boot

The ISO is unsigned. On PCs with UEFI Secure Boot enabled, **disable Secure Boot** in firmware settings before booting the USB stick. Both **UEFI x86_64** and **Legacy BIOS / CSM** boot are supported.

## GRUB Boot Menu Entries

1. **AetherOS Live (Default - Ephemeral RAM)** — runs cleanly in RAM without touching internal disks.
2. **AetherOS Live (Persistent USB Storage)** — enables Debian `live-boot` persistence if a `persistence` partition is present.
3. **AetherOS Live (Copy to RAM - Ejectable USB)** — copies `filesystem.squashfs` to RAM so the USB stick can be removed after boot.
4. **AetherOS Live (Safe Graphics / nomodeset)** — fallback for GPUs needing basic framebuffer output.
5. **AetherOS Live (Verbose Diagnostics / Serial)** — full kernel/systemd boot logs on VGA and `ttyS0` (`115200n8`).

## Optional USB Persistence

To save AetherOS state, memory, and files across reboots when selecting boot entry **2**:

1. Create a second partition on the remaining free space of the USB stick (using `fdisk`, `parted`, or `gparted`).
2. Format it as `ext4` with label `persistence`:
   ```bash
   sudo mkfs.ext4 -L persistence /dev/sdX3
   ```
3. Mount it and add `/ union` to `persistence.conf`:
   ```bash
   sudo mount /dev/sdX3 /mnt
   echo "/ union" | sudo tee /mnt/persistence.conf
   sudo umount /mnt
   ```

## Offline vs. Online Extras

Out of the box, the Live ISO boots **100% offline** with:
- Built-in SQLite vector store (`AETHER_VECTOR_BACKEND=sqlite`) — no ChromaDB required.
- Deterministic offline fallback planner in `aether-orchestrator` for safe read-only system intents (`df -h`, `free -h`, `uptime`, `systemctl status`, `ls -la`).
- Local subagent runner fallback in `meta-agent` — no Podman required.
- Self-contained web dashboard at `http://127.0.0.1:8011/`.

Once connected to Wi-Fi or Ethernet (`nmtui` or `nmcli`), opt into heavier extras on demand:

```bash
sudo aether setup --install-ollama
aether setup --pull-model qwen2.5:3b
sudo aether setup --install-podman
sudo aether setup --install-desktop
aether setup --install-chromadb
```

## Release Verification Matrix

Before distributing an ISO build, verify:

| Check | Command / Evidence |
|-------|--------------------|
| Checksum integrity | `sha256sum -c dist/SHA256SUMS` |
| Hybrid BIOS + UEFI layout | `xorriso -indev dist/*.iso -report_el_torito plain -report_system_area plain` |
| UEFI OVMF USB-stick boot | `dist/qemu-verification-report.json` (`results.uefi.status == "PASS"`) |
| Legacy BIOS disk boot | `dist/qemu-verification-report.json` (`results.bios.status == "PASS"`) |
| Core services & API | `aether verify --strict` inside booted image (all 10 units `active`) |
| End-to-end agent pipeline | `aether-shell "show disk usage"` → plan `df -h` → `--approve` → `Executed: 1` → audit recorded |
| Physical hardware test | Flash USB, disable Secure Boot if needed, verify network/keyboard/video on target PC |
