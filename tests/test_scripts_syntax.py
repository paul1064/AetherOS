from __future__ import annotations

import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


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
    scripts = _shell_scripts()
    assert len(scripts) >= 15
    for script in scripts:
        proc = subprocess.run(["bash", "-n", str(script)], text=True, capture_output=True)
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
