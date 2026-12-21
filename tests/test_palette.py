from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "lib"))

from aether_palette import (  # noqa: E402
    find_local_command,
    launch_resolved,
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


def test_palette_launches_existing_exe(tmp_path: Path) -> None:
    exe_path = tmp_path / "tool.exe"
    exe_path.write_bytes(b"mz")
    result = resolve_palette_command(str(exe_path))
    assert result["action"] == "launch"
    assert result["target"] == str(exe_path)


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
    target = str(REPO_ROOT / "bin" / "aether-live-hub")
    launch_resolved({"kind": "bash", "target": target})
    assert calls == [["bash", target]]
