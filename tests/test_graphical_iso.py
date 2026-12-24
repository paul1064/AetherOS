from __future__ import annotations

import os
import stat
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
TTY1_CHECK = '[[ "$(tty 2>/dev/null || true)" == "/dev/tty1" ]]'


def _read(rel: str) -> str:
    return (REPO_ROOT / rel).read_text(encoding="utf-8")


def _extract_heredoc(marker: str) -> str:
    text = _read("iso/build-iso.sh")
    start = text.index(marker) + len(marker)
    end = text.index("\nEOF\n", start)
    return text[start:end] + "\n"


def _live_bash_profile() -> str:
    return _extract_heredoc('cat > "${CHROOT_DIR}/home/${LIVE_USER}/.bash_profile" <<\'EOF\'\n')


def _live_session_profile_d() -> str:
    return _extract_heredoc(
        'cat > "${CHROOT_DIR}/etc/profile.d/zz-aetheros-live-session.sh" <<\'EOF\'\n'
    )


def test_desktop_profile_ships_chromium_and_graphical_login() -> None:
    build = _read("iso/build-iso.sh")
    bash_profile = _live_bash_profile()
    session_profile = _live_session_profile_d()
    assert "chromium" in build
    assert "aether-live-login" in build
    assert "zz-aetheros-live-session.sh" in build
    assert "/etc/profile.d/zz-aetheros-live-session.sh" in build
    assert "exec aether-live-login" in build
    assert "fonts-liberation" in build
    # PR #11 guarded the text-hub TTY1 autostart so Drop to Bash can open a
    # nested login shell. Keep asserting the tty1 check itself, plus both
    # re-entry guards that stop profile.d and bash_profile from looping.
    assert TTY1_CHECK in bash_profile
    assert TTY1_CHECK in session_profile
    assert "AETHER_LIVE_HUB_ACTIVE" in bash_profile
    assert "aether-live-hub" in bash_profile
    assert "AETHER_LIVE_SESSION_ACTIVE" in session_profile
    assert "exec aether-live-login" in session_profile


def _write_login_stubs(bindir: Path, log_path: Path, tty_name: str) -> None:
    bindir.mkdir()
    tty_stub = bindir / "tty"
    tty_stub.write_text(f"#!/bin/sh\necho {tty_name}\n", encoding="utf-8")
    tty_stub.chmod(0o755)
    for name, token in (
        ("aether-live-login", "LOGIN_START"),
        ("aether-live-hub", "HUB_START"),
    ):
        stub = bindir / name
        stub.write_text(
            "#!/bin/sh\n"
            f'echo {token} >> "{log_path}"\n'
            "exit 0\n",
            encoding="utf-8",
        )
        stub.chmod(0o755)


def _run_tty_login_startup(
    tmp_path: Path,
    *,
    tty_name: str,
    extra_env: dict[str, str] | None = None,
) -> tuple[subprocess.CompletedProcess[str], str]:
    profile_d = tmp_path / "zz-aetheros-live-session.sh"
    bash_profile = tmp_path / "bash_profile"
    log_path = tmp_path / "events.log"
    bindir = tmp_path / "bin"
    profile_d.write_text(_live_session_profile_d(), encoding="utf-8")
    bash_profile.write_text(_live_bash_profile(), encoding="utf-8")
    _write_login_stubs(bindir, log_path, tty_name)

    env = os.environ.copy()
    env["PATH"] = f"{bindir}:{env.get('PATH', '')}"
    env["HOME"] = str(tmp_path)
    env.pop("AETHER_LIVE_HUB_ACTIVE", None)
    env.pop("AETHER_LIVE_SESSION_ACTIVE", None)
    if extra_env:
        env.update(extra_env)

    proc = subprocess.run(
        [
            "bash",
            "--noprofile",
            "--norc",
            "-c",
            f'source "{profile_d}"; source "{bash_profile}"; echo PROFILE_CONTINUED',
        ],
        text=True,
        capture_output=True,
        env=env,
        timeout=10,
    )
    events = log_path.read_text(encoding="utf-8") if log_path.exists() else ""
    return proc, events


@pytest.mark.skipif(os.name == "nt", reason="live TTY1 login startup requires POSIX bash")
def test_tty1_login_starts_graphical_session_without_text_hub_loop(tmp_path: Path) -> None:
    proc, events = _run_tty_login_startup(tmp_path, tty_name="/dev/tty1")
    assert proc.returncode == 0, proc.stderr
    assert events.splitlines() == ["LOGIN_START"]
    # profile.d execs the graphical login, so bash_profile must not also start the hub.
    assert "PROFILE_CONTINUED" not in proc.stdout
    assert "HUB_START" not in events


@pytest.mark.skipif(os.name == "nt", reason="live TTY1 login startup requires POSIX bash")
def test_nested_tty1_login_does_not_reenter_graphical_or_text_autostart(tmp_path: Path) -> None:
    proc, events = _run_tty_login_startup(
        tmp_path,
        tty_name="/dev/tty1",
        extra_env={
            "AETHER_LIVE_SESSION_ACTIVE": "1",
            "AETHER_LIVE_HUB_ACTIVE": "1",
        },
    )
    assert proc.returncode == 0, proc.stderr
    assert events == ""
    assert "PROFILE_CONTINUED" in proc.stdout


@pytest.mark.skipif(os.name == "nt", reason="live TTY1 login startup requires POSIX bash")
def test_serial_login_does_not_autostart_graphical_or_text_hub(tmp_path: Path) -> None:
    proc, events = _run_tty_login_startup(tmp_path, tty_name="/dev/ttyS0")
    assert proc.returncode == 0, proc.stderr
    assert events == ""
    assert "PROFILE_CONTINUED" in proc.stdout


def test_release_workflow_builds_desktop_profile() -> None:
    workflow = _read(".github/workflows/iso.yml")
    assert 'profile="${INPUT_PROFILE:-desktop}"' in workflow
    assert 'default: "desktop"' in workflow
    assert "2147483648" in workflow
    assert "bin/aether-web-desk" in workflow
    assert "desktop/**" in workflow
    assert "tests/test_graphical_iso.py" in workflow
    assert "tests/test_live_usability.py" in workflow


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
