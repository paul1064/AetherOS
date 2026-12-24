from __future__ import annotations

import os
import stat
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def _read(rel: str) -> str:
    return (REPO_ROOT / rel).read_text(encoding="utf-8")


def test_desktop_profile_ships_chromium_and_graphical_login() -> None:
    build = _read("iso/build-iso.sh")
    assert "chromium" in build
    assert "aether-live-login" in build
    assert "zz-aetheros-live-session.sh" in build
    assert "/etc/profile.d/zz-aetheros-live-session.sh" in build
    assert "exec aether-live-login" in build
    assert "fonts-liberation" in build
    # Keep the text-hub bash_profile hunk mergeable with the Drop-to-Bash fix.
    assert 'if [[ "$(tty 2>/dev/null || true)" == "/dev/tty1" ]]' in build


def test_release_workflow_builds_desktop_profile() -> None:
    workflow = _read(".github/workflows/iso.yml")
    assert 'profile="${INPUT_PROFILE:-desktop}"' in workflow
    assert 'default: "desktop"' in workflow
    assert "2147483648" in workflow
    assert "bin/aether-web-desk" in workflow
    assert "desktop/**" in workflow


def test_web_desk_launcher_waits_and_keeps_sandbox() -> None:
    launcher = REPO_ROOT / "bin" / "aether-web-desk"
    text = launcher.read_text(encoding="utf-8")
    assert launcher.stat().st_mode & stat.S_IXUSR
    assert "healthz" in text
    assert "--no-sandbox" not in text
    assert "--ozone-platform=wayland" in text
    assert "EUID" in text

    env = os.environ.copy()
    env["AETHER_WEB_DESK_DRY_RUN"] = "1"
    env["AETHER_DESK_WAIT_SECS"] = "1"
    env["PATH"] = f"/usr/bin:/bin:{env.get('PATH', '')}"
    proc = subprocess.run(
        ["bash", str(launcher)],
        text=True,
        capture_output=True,
        env=env,
        timeout=10,
    )
    # Chromium is usually absent on the unit-test runner; the script must fail
    # closed instead of inventing a --no-sandbox launch.
    if proc.returncode == 0:
        assert "--no-sandbox" not in proc.stdout
        assert "--app=" in proc.stdout
        assert "wayland" in proc.stdout
    else:
        assert "Chromium is not installed" in proc.stderr or "live user" in proc.stderr


def test_session_software_renderer_dry_run(monkeypatch, tmp_path: Path) -> None:
    session = REPO_ROOT / "bin" / "aether-session"
    env = os.environ.copy()
    env["AETHER_SESSION_DRY_RUN"] = "1"
    env["AETHER_WLR_RENDERER"] = "pixman"
    proc = subprocess.run(
        ["bash", str(session)],
        text=True,
        capture_output=True,
        env=env,
        timeout=10,
    )
    assert proc.returncode == 0, proc.stderr
    assert "renderer=pixman" in proc.stdout

    env["AETHER_WLR_RENDERER"] = "gles2"
    proc = subprocess.run(
        ["bash", str(session)],
        text=True,
        capture_output=True,
        env=env,
        timeout=10,
    )
    assert proc.returncode == 0, proc.stderr
    # Explicit gles2 override must win even if the test host looks virtualized.
    assert "renderer=gles2" in proc.stdout


def test_session_retries_pixman_and_login_falls_back_to_hub() -> None:
    session = _read("bin/aether-session")
    login = _read("bin/aether-live-login")
    assert "WLR_RENDERER=pixman" in session
    assert "retrying with pixman" in session
    assert "systemd-detect-virt" in session
    assert "aether-live-hub" in login
    assert "Graphical session failed" in login
    assert "bash --noprofile --norc -i" in login


def test_iso_builder_rejects_oversized_release_asset() -> None:
    build = _read("iso/build-iso.sh")
    assert "2147483648" in build
    assert "2 GiB release-asset limit" in build
