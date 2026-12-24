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

> **Security Note**: On the graphical ISO, TTY1 autologins into the Wayland session and opens the Chromium web desk. If the graphical session cannot start, TTY1 falls back to `aether-live-hub`. The `minimal` profile still autologins TTY1 into `aether-live-hub`. The serial console (`ttyS0`) provides a standard login prompt. Because the live credentials (`aether`/`aether` with passwordless `sudo`) are public, **SSH (`openssh-server` / `ssh.service`) is NOT installed and is disabled/masked by default** in the Live ISO. To opt into SSH inside a live session, change the password first (`passwd aether`), then explicitly install and enable it (`sudo apt-get install -y openssh-server && sudo systemctl unmask ssh && sudo systemctl enable --now ssh`).

## Build Profiles

| Profile | Contents | Typical Use |
|---------|----------|-------------|
| `minimal` | Debian 12 base, Linux kernel, NetworkManager, diagnostics, AetherOS core stack (10 services + SQLite vector store + HTTP dashboard on `127.0.0.1:8011`) | Fast USB boot, servers, recovery, text live hub |
| `desktop` (release / default) | Everything in `minimal` plus Sway, Waybar, Foot, Fuzzel, `seatd`, and Chromium | Graphical live session that opens the web desk offline |

The v0.13.0.0.1 release ISO is the `desktop` profile. CI builds that profile on GitHub-hosted `ubuntu-24.04` runners through `.github/workflows/iso.yml` (`workflow_dispatch`, ISO/desktop pull requests, and `v*` tags). Tag builds publish `aetheros-live-<version>-amd64.iso`, `SHA256SUMS`, the provenance manifest, and `qemu-verification-report.json` to the matching GitHub Release so the Windows installer can verify the download. The ISO must stay under GitHub's 2 GiB per-asset limit.

Build locally on Ubuntu 24.04 / Debian 12:

```bash
sudo apt-get update && sudo apt-get install -y \
  debootstrap debian-archive-keyring squashfs-tools xorriso \
  grub-pc-bin grub-efi-amd64-bin grub-common mtools dosfstools \
  ovmf qemu-system-x86

sudo bash iso/build-iso.sh --profile desktop --output dist
```

Verify the resulting ISO inside QEMU (UEFI Secure Boot with Microsoft UEFI CA, standard UEFI, and Legacy BIOS):

```bash
bash iso/verify-iso-qemu.sh dist/aetheros-live-0.13.0.0.1-amd64.iso --mode all
```

## Flashing to a USB Stick

Always verify the checksum first:

```bash
cd dist && sha256sum -c SHA256SUMS
```

### Linux (`dd`)

Replace `/dev/sdX` with your USB drive (check with `lsblk` — **all data on that drive will be erased**):

```bash
sudo dd if=aetheros-live-0.13.0.0.1-amd64.iso of=/dev/sdX bs=4M status=progress conv=fsync
sync
```

### Windows (GUI Companion & USB Preparation)

- **AetherOS Windows Companion GUI (`windows/AetherOS-Installer.bat`)**: Native zero-dependency PowerShell WPF GUI you can run while Windows is still running to back up folders (Robocopy), safely shrink a Windows partition for dual-boot (with 20 GB headroom guard + Dry-Run mode), pick desktop/keymap/Ollama/Podman presets without memorizing shell commands (`aetheros-preseed.env`), verify ISO SHA-256 checksums, and reboot into UEFI.
- **Rufus**: select the ISO and write in **DD Image mode** (recommended for hybrid MBR/GPT live ISOs).
- **BalenaEtcher**: select the ISO, choose the USB stick, and flash directly.
- **Ventoy**: copy `aetheros-live-0.13.0.0.1-amd64.iso` onto your Ventoy USB partition.

### Installing onto Disk (`aetheros-install`)

- **Overlay install (supported)**: install Debian 12 onto your target partition first, mount it at `/mnt/aether-target`, and run:
  ```bash
  sudo aetheros-install --root-mount /mnt/aether-target
  ```
- **Disk layout skeleton (experimental)**: `--disk /dev/sdX --partition` only creates a blank GPT/Btrfs partition skeleton and copies `/opt/aetheros` (it does **not** run `debootstrap` or install a kernel/GRUB yet), and is guarded behind `--i-understand-experimental`.

### UEFI & Secure Boot

The ISO supports **UEFI Secure Boot out of the box** using Debian 12's official Microsoft-UEFI-CA-signed boot chain:

`UEFI Firmware (Microsoft UEFI CA)` → `shimx64.efi.signed` (Shim 16.1, installed as `BOOTX64.EFI`) → `gcdx64.efi.signed` (`grubx64.efi`) → Debian-signed `linux-image-amd64` (`/live/vmlinuz`).

Both **UEFI x86_64 (with or without Secure Boot)** and **Legacy BIOS / CSM** boot are supported. On tightly locked enterprise laptops whose firmware allows only the Microsoft Windows CA (with the Microsoft Third-Party UEFI CA disabled) or locks out USB booting via BIOS admin policy, external Linux media may still be blocked by firmware policy.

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
- Self-contained web desk at `http://127.0.0.1:8011/`, opened automatically in Chromium on the graphical ISO. The launcher waits for the local API, so a slow desk start still lands on the UI. Reopen the window with `Super+P` or `Super+B`. `Ctrl+Shift+P` opens the command palette inside Chromium.
- Optional Gemini app building: paste a free Google AI Studio key into the desk panel **Gemini-Schlüssel**. Get a key at [https://aistudio.google.com/apikey](https://aistudio.google.com/apikey) (`aistudio.google.com/apikey`). Prompts then go to Google. Without a key, or without internet, the desk stays fully offline and uses the previous fallback.
- Sway starts with the pixman software renderer in virtual machines or when no usable GPU is present, and retries pixman if the first compositor start fails. Real machines keep hardware acceleration. If graphics fail completely, TTY1 opens the text live hub instead of restarting the session in a loop.

## Wi-Fi, Gemini key, and online extras

The live ISO boots offline. Gemini needs internet, so connect first:

1. Press `Super+Return` to open Foot (or `Ctrl+Alt+F2` for a text console).
2. Run `nmtui`, choose **Activate a connection**, pick the Wi-Fi network, and enter the password.
3. Alternatively run `nmcli device wifi list` and `nmcli device wifi connect <SSID> password <password>`.

`nmtui` is a terminal UI. Typing `nmtui` in the web desk palette is not a reliable way to open it, because the palette starts allowlisted programs without a terminal.

After the network is up, enter a Gemini key in the desk:

1. Open [https://aistudio.google.com/apikey](https://aistudio.google.com/apikey) on another device if the live browser should stay on the desk, or open that address from the desk link.
2. Create a free key and paste it into **Gemini-Schlüssel**.
3. Leave **Dauerhaft speichern** unchecked unless you booted with USB persistence and accept that the key is then stored on the stick.
4. Save. The desk verifies the key when online and shows **Kein Schlüssel**, **Schlüssel gesetzt**, **Schlüssel abgelehnt**, or **Kein Internet**.
5. Use `Ctrl+Shift+P` and describe the app. A Gemini build is labeled as built by Gemini. Fallback pages stay labeled as offline placeholders.

The default model is `gemini-3.5-flash-lite`. Override it with `GEMINI_MODEL`. The key is sent only to Google's Gemini API. By default it lives in `/run/aetheros/gemini.key` for the current session and is gone after reboot. Permanent storage uses `/var/lib/aetheros/gemini.key` only after the explicit persist choice. Key files are mode `0600`. The key is never returned by the desk API.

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
| UEFI Secure Boot (Microsoft CA) | `dist/qemu-verification-report.json` (`results["uefi-secureboot"].status == "PASS"` and `mokutil --sb-state` → `SecureBoot enabled`) |
| Standard UEFI OVMF USB-stick boot | `dist/qemu-verification-report.json` (`results.uefi.status == "PASS"`) |
| Legacy BIOS disk boot | `dist/qemu-verification-report.json` (`results.bios.status == "PASS"`) |
| Core services & API | `aether verify --strict` inside booted image (all 10 units `active`) |
| Graphical web desk | Chromium shows `http://127.0.0.1:8011/`; `Ctrl+Shift+P` opens the palette; `Super+P` reopens the desk |
| Gemini key panel | Desk shows **Gemini-Schlüssel**, AI Studio address, and state **Kein Schlüssel** until a key is saved |
| End-to-end agent pipeline | `aether-shell "show disk usage"` → plan `df -h` → `--approve` → `Executed: 1` → audit recorded |
| Physical hardware test | Flash USB, boot under UEFI Secure Boot, verify network/keyboard/video on target PC |
