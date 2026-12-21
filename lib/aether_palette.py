#!/usr/bin/env python3
# MIT License
"""Resolve Ctrl+Shift+P palette commands for the AetherOS shell."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from aether_core import AETHER_ROOT
from aether_runtime import working_bash
from aether_swarm import PROMPT_MAX_CHARS

DAW_HINTS = ("ableton", "daw", "tekno", "synth")
LOCAL_COMMANDS = (
    "aether-operator",
    "aether-verify",
    "aether-tweaks",
    "aether-desk",
    "aether-status",
    "aether-live-hub",
    "aether-setup",
    "foot",
    "nmtui",
    "htop",
    "waybar",
)
SHELL_PREFIXES = (
    "sudo ",
    "rm ",
    "mv ",
    "chmod ",
    "chown ",
    "dd ",
    "mkfs",
    "systemctl ",
    "apt ",
    "reboot",
    "shutdown",
    "kill ",
)
SHELL_BINARIES = {
    "ls",
    "df",
    "ps",
    "cat",
    "uname",
    "ip",
    "ss",
    "mount",
    "umount",
    "kill",
}


def _ableton_search_roots() -> list[Path]:
    roots: list[Path] = []
    for key, fallback in (
        ("ProgramData", r"C:\ProgramData"),
        ("ProgramFiles", r"C:\Program Files"),
        ("ProgramFiles(x86)", r"C:\Program Files (x86)"),
        ("LOCALAPPDATA", ""),
    ):
        value = os.environ.get(key) or fallback
        if value:
            roots.append(Path(value) / "Ableton")
    return roots


def find_ableton_executable() -> str | None:
    matches: list[Path] = []
    for root in _ableton_search_roots():
        if not root.exists():
            continue
        matches.extend(root.rglob("Ableton Live*.exe"))
    files = [path for path in matches if path.is_file() and "uninstall" not in path.name.lower()]
    if not files:
        return None
    files.sort(key=lambda path: path.stat().st_mtime, reverse=True)
    return str(files[0])


def _repo_bin(name: str) -> Path | None:
    candidate = AETHER_ROOT / "bin" / name
    if candidate.is_file():
        return candidate
    return None


def script_kind(path: Path) -> str:
    try:
        first_line = path.read_text(encoding="utf-8", errors="ignore").splitlines()[:1]
    except OSError:
        return "bash"
    shebang = first_line[0] if first_line else ""
    if "python" in shebang.lower():
        return "python"
    return "bash"


def find_local_command(name: str) -> dict[str, str] | None:
    key = name.strip()
    if not key or any(sep in key for sep in ("/", "\\", " ")):
        if not key.lower().endswith(".exe"):
            return None
    repo = _repo_bin(key)
    if repo is not None:
        return {
            "kind": script_kind(repo),
            "command": key,
            "target": str(repo),
            "label": key,
        }
    found = shutil.which(key)
    if found:
        return {
            "kind": "cli",
            "command": key,
            "target": found,
            "label": key,
        }
    return None


def local_matches(prompt: str) -> list[dict[str, str]]:
    lowered = prompt.strip().lower()
    matches: list[dict[str, str]] = []
    if not lowered:
        for name in LOCAL_COMMANDS:
            found = find_local_command(name)
            if found:
                matches.append(
                    {
                        "match_type": "local",
                        "label": found["label"],
                        "command": found["command"],
                    }
                )
        return matches[:8]
    for name in LOCAL_COMMANDS:
        if name.startswith(lowered) or lowered in name:
            found = find_local_command(name)
            if found:
                matches.append(
                    {
                        "match_type": "local",
                        "label": found["label"],
                        "command": found["command"],
                    }
                )
    exact = find_local_command(prompt.strip())
    if exact and all(item["command"] != exact["command"] for item in matches):
        matches.insert(
            0,
            {
                "match_type": "local",
                "label": exact["label"],
                "command": exact["command"],
            },
        )
    return matches[:8]


def looks_like_shell(prompt: str) -> bool:
    stripped = prompt.strip()
    lowered = stripped.lower()
    if not stripped:
        return False
    if any(char in stripped for char in ("|", "&", ";", "`", "$(")):
        return True
    if lowered.startswith(SHELL_PREFIXES):
        return True
    first = lowered.split()[0]
    return first in SHELL_BINARIES


def resolve_palette_command(text: str) -> dict[str, Any]:
    if len(text) > PROMPT_MAX_CHARS:
        return {
            "action": "invalid",
            "message": "Prompt zu lang (max. 2000 Zeichen)",
        }
    prompt = text.strip()
    lowered = prompt.lower()
    if not prompt:
        return {"action": "empty", "message": "Leerer Befehl"}

    exe_candidate = Path(prompt.strip('"'))
    if exe_candidate.suffix.lower() == ".exe" and exe_candidate.is_file():
        return {
            "action": "launch",
            "match_type": "local",
            "kind": "exe",
            "label": exe_candidate.name,
            "command": str(exe_candidate),
            "target": str(exe_candidate),
            "message": f"Starte {exe_candidate.name}",
        }

    local = find_local_command(prompt)
    if local is not None:
        return {
            "action": "launch",
            "match_type": "local",
            "kind": local["kind"],
            "label": local["label"],
            "command": local["command"],
            "target": local["target"],
            "message": f"Starte {local['label']}",
        }

    if any(hint in lowered for hint in DAW_HINTS):
        target = find_ableton_executable()
        if target:
            return {
                "action": "launch",
                "match_type": "local",
                "kind": "exe",
                "label": "Ableton Live",
                "command": target,
                "target": target,
                "message": "Ableton Live wird gestartet",
            }
        return {
            "action": "missing",
            "match_type": "local",
            "label": "Ableton Live",
            "message": "Ableton Live ist auf diesem System nicht installiert",
        }

    if looks_like_shell(prompt):
        return {
            "action": "proposal",
            "match_type": "governance",
            "command": prompt,
            "message": "Systembefehl braucht Freigabe. Es wird ein Proposal angelegt.",
        }

    return {
        "action": "swarm",
        "match_type": "swarm",
        "prompt": prompt,
        "command": "swarm",
        "message": "Swarm-Auftrag eingereiht",
        "matches": local_matches(prompt),
    }


def preview_palette_command(text: str) -> dict[str, Any]:
    resolved = resolve_palette_command(text)
    resolved["matches"] = local_matches(text)
    return resolved


def launch_target(target: str) -> None:
    path = Path(target)
    if not path.is_file():
        raise FileNotFoundError(target)
    subprocess.Popen(  # noqa: S603
        [str(path)],
        cwd=str(path.parent),
        close_fds=os.name != "nt",
    )


def launch_resolved(resolved: dict[str, Any]) -> None:
    kind = str(resolved.get("kind") or "")
    target = str(resolved.get("target") or "")
    if kind == "python":
        subprocess.Popen(  # noqa: S603
            [sys.executable, target],
            cwd=str(AETHER_ROOT),
            close_fds=os.name != "nt",
        )
        return
    if kind == "bash":
        bash = working_bash()
        command = [bash, target] if bash else [target]
        subprocess.Popen(  # noqa: S603
            command,
            cwd=str(AETHER_ROOT),
            close_fds=os.name != "nt",
        )
        return
    if kind == "cli":
        subprocess.Popen(  # noqa: S603
            [target],
            close_fds=os.name != "nt",
        )
        return
    launch_target(target)
