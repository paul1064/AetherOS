from __future__ import annotations

import fcntl
import os
import pty
import select
import struct
import sys
import termios
import time
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]


def _set_winsize(fd: int, rows: int = 24, cols: int = 80) -> None:
    packed = struct.pack("HHHH", rows, cols, 0, 0)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, packed)


def _read_available(fd: int, timeout: float) -> bytes:
    end = time.time() + timeout
    chunks: list[bytes] = []
    while time.time() < end:
        remaining = max(0.0, end - time.time())
        ready, _, _ = select.select([fd], [], [], remaining)
        if not ready:
            break
        try:
            data = os.read(fd, 4096)
        except OSError:
            break
        if not data:
            break
        chunks.append(data)
        end = min(end, time.time() + 0.15)
    return b"".join(chunks)


def _wait_for(fd: int, needle: bytes, timeout: float) -> bytes:
    end = time.time() + timeout
    buf = b""
    while time.time() < end:
        buf += _read_available(fd, min(0.4, max(0.0, end - time.time())))
        if needle in buf:
            return buf
    return buf


def _spawn(argv: list[str], env: dict[str, str], cwd: str | None = None) -> tuple[int, int]:
    pid, fd = pty.fork()
    if pid == 0:
        os.chdir(cwd or str(REPO_ROOT))
        os.execvpe(argv[0], argv, env)
    _set_winsize(fd)
    return pid, fd


def _stop(pid: int, fd: int) -> None:
    try:
        os.close(fd)
    except OSError:
        pass
    try:
        os.kill(pid, 9)
    except OSError:
        pass
    try:
        os.waitpid(pid, 0)
    except ChildProcessError:
        pass


def _live_bash_profile() -> str:
    text = (REPO_ROOT / "iso" / "build-iso.sh").read_text(encoding="utf-8")
    marker = 'cat > "${CHROOT_DIR}/home/${LIVE_USER}/.bash_profile" <<\'EOF\'\n'
    start = text.index(marker) + len(marker)
    end = text.index("\nEOF\n", start)
    return text[start:end] + "\n"


@pytest.mark.skipif(os.name == "nt", reason="curses desk requires a POSIX pty")
def test_desk_prompt_accepts_typed_input() -> None:
    env = os.environ.copy()
    env["TERM"] = "xterm"
    env["AETHER_ROOT"] = str(REPO_ROOT)
    env["PYTHONPATH"] = str(REPO_ROOT / "lib")
    pid, fd = _spawn([sys.executable, str(REPO_ROOT / "bin" / "aether-desk")], env)
    try:
        boot = _wait_for(fd, b"p prompt", timeout=8)
        assert b"p prompt" in boot, boot[-500:]
        os.write(fd, b"p")
        prompt = _wait_for(fd, b"Intent:", timeout=3)
        assert b"Intent:" in prompt, prompt[-500:]
        typed = b"hello-desk-input"
        os.write(fd, typed)
        echoed = _wait_for(fd, typed, timeout=3)
        assert typed in echoed, echoed[-500:]
        os.write(fd, b"\n")
        os.write(fd, b"q")
    finally:
        _stop(pid, fd)


@pytest.mark.skipif(os.name == "nt", reason="live hub drop-to-bash requires a POSIX pty")
def test_live_hub_drop_to_bash_gives_shell_and_returns(tmp_path: Path) -> None:
    home = tmp_path / "home"
    bindir = tmp_path / "bin"
    home.mkdir()
    bindir.mkdir()
    (home / ".bashrc").write_text("# test bashrc\n", encoding="utf-8")
    (home / ".bash_profile").write_text(_live_bash_profile(), encoding="utf-8")

    tty_stub = bindir / "tty"
    tty_stub.write_text("#!/bin/sh\necho /dev/tty1\n", encoding="utf-8")
    tty_stub.chmod(0o755)
    (bindir / "aether-live-hub").symlink_to(REPO_ROOT / "bin" / "aether-live-hub")

    env = os.environ.copy()
    env["HOME"] = str(home)
    env["TERM"] = "xterm"
    env["PATH"] = f"{bindir}:{REPO_ROOT / 'bin'}:{env.get('PATH', '')}"
    env["AETHER_ROOT"] = str(REPO_ROOT)
    env["AETHER_MODE"] = "live"
    env.pop("AETHER_LIVE_HUB_ACTIVE", None)

    pid, fd = _spawn(["bash", "-l"], env, cwd=str(home))
    try:
        boot = _wait_for(fd, b"Drop to Bash", timeout=8)
        assert b"Drop to Bash" in boot, boot[-800:]
        os.write(fd, b"b")
        after_choice = _read_available(fd, 2.0)
        # The typed command contains ${BASH_VERSION}; only a real Bash prints SHELL:5...
        os.write(fd, b"echo SHELL:${BASH_VERSION}\n")
        probe = _wait_for(fd, b"SHELL:5", timeout=4)
        combined = after_choice + probe
        assert b"SHELL:5" in combined, combined[-800:]
        assert b"Select option:" not in probe, probe[-800:]
        os.write(fd, b"exit\n")
        back = _wait_for(fd, b"Select option:", timeout=5)
        assert b"Select option:" in back, back[-800:]
        os.write(fd, b"q")
    finally:
        _stop(pid, fd)


def test_live_bash_profile_keeps_tty1_autostart() -> None:
    profile = _live_bash_profile()
    assert "/dev/tty1" in profile
    assert "aether-live-hub" in profile
    assert "AETHER_LIVE_HUB_ACTIVE" in profile
