from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "lib"))

from aether_runtime import working_bash  # noqa: E402


def _shell_scripts() -> list[Path]:
    scripts: list[Path] = []
    candidates = [
        REPO_ROOT / "install.sh",
        *sorted((REPO_ROOT / "bootstrap").glob("*.sh")),
        *sorted((REPO_ROOT / "install").glob("*.sh")),
        *sorted((REPO_ROOT / "iso").glob("*.sh")),
        *sorted((REPO_ROOT / "containers" / "subagent-base").glob("*.sh")),
    ]
    for path in sorted((REPO_ROOT / "bin").iterdir()):
        if path.is_file():
            first_line = path.read_text(encoding="utf-8", errors="ignore").splitlines()[:1]
            if first_line and "bash" in first_line[0]:
                candidates.append(path)
    for path in candidates:
        if path.exists() and path not in scripts:
            scripts.append(path)
    return scripts


def test_shell_scripts_syntax() -> None:
    bash_path = working_bash()
    if bash_path is None:
        pytest.skip("working bash is not available")
    scripts = _shell_scripts()
    assert len(scripts) >= 15
    for script in scripts:
        proc = subprocess.run([bash_path, "-n", str(script)], text=True, capture_output=True)
        assert proc.returncode == 0, f"bash -n failed for {script}: {proc.stderr}"


def test_no_hardcoded_legacy_user_or_desktop_path() -> None:
    scan_dirs = [
        "bin",
        "lib",
        "agents",
        "config",
        "systemd",
        "bootstrap",
        "install",
        "desktop",
        "iso",
    ]
    forbidden = ("miqua", "/home/miqua", "Desktop/AetherOS")
    offenders: list[str] = []
    for rel_dir in scan_dirs:
        base = REPO_ROOT / rel_dir
        if not base.exists():
            continue
        for file_path in base.rglob("*"):
            if not file_path.is_file():
                continue
            if "work" in file_path.parts or "__pycache__" in file_path.parts:
                continue
            text = file_path.read_text(encoding="utf-8", errors="ignore")
            for token in forbidden:
                if token in text:
                    offenders.append(f"{file_path.relative_to(REPO_ROOT)}: {token}")
    assert not offenders, f"Found hardcoded legacy refs: {offenders}"


def test_systemd_units_non_blocking_network() -> None:
    for unit_path in sorted((REPO_ROOT / "systemd").glob("*.service")):
        text = unit_path.read_text(encoding="utf-8")
        assert "network-online.target" not in text, f"{unit_path.name} blocks on network-online.target"
        assert "/home/" not in text, f"{unit_path.name} contains hardcoded /home/ path"


def test_python_bins_resolve_symlinks() -> None:
    desk = (REPO_ROOT / "bin" / "aether-desk").read_text(encoding="utf-8")
    assert "Path(__file__).resolve()" in desk


def test_bin_and_install_bash_scripts_resolve_symlinks() -> None:
    for rel_dir in ("bin", "install"):
        for script in sorted((REPO_ROOT / rel_dir).iterdir()):
            if not script.is_file():
                continue
            text = script.read_text(encoding="utf-8", errors="ignore")
            if "BASH_SOURCE[0]" in text:
                assert "readlink -f" in text, f"{script.relative_to(REPO_ROOT)} uses BASH_SOURCE[0] without readlink -f"


def test_install_aetheros_guards_partition_and_missing_root() -> None:
    text = (REPO_ROOT / "install" / "install-aetheros.sh").read_text(encoding="utf-8")
    assert "--i-understand-experimental" in text
    assert "${TARGET_MOUNT}/bin/bash" in text


def test_live_iso_disables_ssh_by_default() -> None:
    text = (REPO_ROOT / "iso" / "build-iso.sh").read_text(encoding="utf-8")
    assert "openssh-server" not in text
    assert "ssh.service" in text
    assert "systemctl mask" in text


def test_desktop_sway_and_waybar_configs_exist() -> None:
    import json

    sway_cfg = REPO_ROOT / "desktop" / "sway" / "config"
    waybar_sway = REPO_ROOT / "desktop" / "waybar" / "config-sway.jsonc"
    desk_html = REPO_ROOT / "desktop" / "desk" / "index.html"
    assert sway_cfg.exists()
    assert "waybar" in sway_cfg.read_text(encoding="utf-8")
    sway_text = sway_cfg.read_text(encoding="utf-8")
    assert "aether-desk" in sway_text
    assert "bindsym $mod+p" in sway_text
    assert "aether-web-desk" in sway_text
    assert "exec aether-web-desk" in sway_text
    assert "xwayland disable" in sway_text
    parsed = json.loads(waybar_sway.read_text(encoding="utf-8"))
    assert "sway/workspaces" in parsed["modules-left"]
    assert desk_html.exists()
    assert "Strg+Shift+P" in desk_html.read_text(encoding="utf-8")
