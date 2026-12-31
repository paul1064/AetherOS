from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "lib"))

from aether_palette import (  # noqa: E402
    find_local_command,
    launch_resolved,
    launch_target,
    resolve_palette_command,
)


def test_palette_routes_daw_prompt_to_ableton_or_missing() -> None:
    result = resolve_palette_command("DAW for Tekno Synths")
    assert result["action"] in {"launch", "missing"}
    assert result["label"] == "Ableton Live"


def test_palette_routes_unknown_prompt_to_swarm() -> None:
    result = resolve_palette_command("build a small tuner")
    assert result["action"] == "swarm"
    assert result["prompt"] == "build a small tuner"


def test_palette_launches_allowlisted_local_command() -> None:
    result = resolve_palette_command("aether-verify")
    assert result["action"] == "launch"
    assert result["command"] == "aether-verify"
    assert result["kind"] == "python"
    target = Path(result["target"]).resolve()
    assert target == (REPO_ROOT / "bin" / "aether-verify").resolve()


def test_palette_rejects_foreign_exe_path(tmp_path: Path) -> None:
    exe_path = tmp_path / "tool.exe"
    exe_path.write_bytes(b"mz")
    result = resolve_palette_command(str(exe_path))
    assert result["action"] == "invalid"
    quoted = resolve_palette_command(f'"{exe_path}"')
    assert quoted["action"] == "invalid"


def test_palette_detects_python_and_bash_shebangs() -> None:
    python_bin = find_local_command("aether-verify")
    bash_bin = find_local_command("aether-live-hub")
    assert python_bin is not None
    assert bash_bin is not None
    assert python_bin["kind"] == "python"
    assert bash_bin["kind"] == "bash"
    launch = resolve_palette_command("aether-live-hub")
    assert launch["action"] == "launch"
    assert launch["kind"] == "bash"


def test_launch_resolved_starts_bash_scripts_with_working_bash(monkeypatch) -> None:
    calls: list[list[str]] = []

    def fake_popen(command, **_kwargs):  # noqa: ANN001
        calls.append(list(command))
        return None

    monkeypatch.setattr("aether_palette.working_bash", lambda: "bash")
    monkeypatch.setattr("aether_palette.subprocess.Popen", fake_popen)
    target = str((REPO_ROOT / "bin" / "aether-live-hub").resolve())
    launch_resolved({"kind": "bash", "command": "aether-live-hub", "target": target})
    assert calls == [["bash", target]]


@pytest.mark.parametrize(
    "prompt",
    [
        "../bin/aether-verify",
        "..\\bin\\aether-verify",
        "bin/../../etc/passwd",
        "aether-verify/../../../etc/passwd",
        str(REPO_ROOT / "bin" / ".." / "bin" / "aether-verify"),
    ],
)
def test_palette_rejects_path_traversal(prompt: str) -> None:
    result = resolve_palette_command(prompt)
    assert result["action"] == "invalid"
    assert find_local_command(prompt) is None


@pytest.mark.parametrize(
    "prompt",
    [
        "/bin/bash",
        "/usr/bin/python3",
        "/etc/passwd",
        "C:\\Windows\\System32\\cmd.exe",
        "C:/Windows/System32/cmd.exe",
    ],
)
def test_palette_rejects_absolute_foreign_paths(prompt: str) -> None:
    result = resolve_palette_command(prompt)
    assert result["action"] == "invalid"
    assert find_local_command(prompt) is None


@pytest.mark.parametrize(
    "prompt",
    [
        "aether-verify; id",
        "aether-verify && /bin/bash",
        "aether-verify | cat",
        "aether-verify`id`",
        "aether-verify$(id)",
        "bash",
        "python3",
        "/bin/sh",
        "htop; rm -rf /",
    ],
)
def test_palette_rejects_shell_metacharacters_and_arbitrary_commands(prompt: str) -> None:
    result = resolve_palette_command(prompt)
    assert result["action"] != "launch"
    if result["action"] != "proposal" and any(token in prompt for token in ("/", "\\", "..")):
        assert result["action"] == "invalid"
    assert find_local_command(prompt) is None


def test_launch_target_rejects_untrusted_paths(tmp_path: Path) -> None:
    foreign = tmp_path / "payload"
    foreign.write_text("#!/bin/sh\n", encoding="utf-8")
    with pytest.raises((PermissionError, FileNotFoundError, ValueError)):
        launch_target(str(foreign))
    with pytest.raises((PermissionError, FileNotFoundError, ValueError)):
        launch_target("/bin/bash")
    with pytest.raises((PermissionError, FileNotFoundError, ValueError)):
        launch_target(str(REPO_ROOT / "bin" / ".." / "lib" / "aether_palette.py"))


def test_launch_resolved_rejects_crafted_targets(monkeypatch, tmp_path: Path) -> None:
    calls: list[list[str]] = []

    def fake_popen(command, **_kwargs):  # noqa: ANN001
        calls.append(list(command))
        return None

    monkeypatch.setattr("aether_palette.subprocess.Popen", fake_popen)
    foreign = tmp_path / "evil"
    foreign.write_text("#!/bin/sh\n", encoding="utf-8")
    with pytest.raises((PermissionError, FileNotFoundError, ValueError)):
        launch_resolved({"kind": "cli", "command": "bash", "target": "/bin/bash"})
    with pytest.raises((PermissionError, FileNotFoundError, ValueError)):
        launch_resolved({"kind": "bash", "command": "aether-live-hub", "target": str(foreign)})
    with pytest.raises((PermissionError, FileNotFoundError, ValueError)):
        launch_resolved(
            {
                "kind": "python",
                "command": "../bin/aether-verify",
                "target": str(REPO_ROOT / "bin" / "aether-verify"),
            }
        )
    assert calls == []


def test_launch_resolved_allows_repo_python_command(monkeypatch) -> None:
    calls: list[list[str]] = []

    def fake_popen(command, **_kwargs):  # noqa: ANN001
        calls.append(list(command))
        return None

    monkeypatch.setattr("aether_palette.subprocess.Popen", fake_popen)
    target = str((REPO_ROOT / "bin" / "aether-verify").resolve())
    launch_resolved({"kind": "python", "command": "aether-verify", "target": target})
    assert len(calls) == 1
    assert calls[0][0] == sys.executable
    assert calls[0][1] == target


def test_shell_proposal_still_requires_governance() -> None:
    proposal = resolve_palette_command("df -h")
    assert proposal["action"] == "proposal"
    assert proposal["match_type"] == "governance"


def test_shell_prefix_with_daw_hint_requires_governance() -> None:
    proposal = resolve_palette_command("sudo ableton")
    assert proposal["action"] == "proposal"
    assert proposal["match_type"] == "governance"
