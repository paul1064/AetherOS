#!/usr/bin/env python3
# MIT License
"""Resolve Ctrl+Shift+P palette commands for the AetherOS shell."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from typing import Any

from aether_core import AETHER_ROOT
from aether_runtime import working_bash
from aether_swarm import PROMPT_MAX_CHARS

DAW_HINTS = ("ableton", "daw", "tekno", "synth")
ABLETON_COMMAND = "ableton-live"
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
SAFE_COMMAND_CHARS = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._+-")
REJECTED_PATH_MESSAGE = "Pfadangaben und Path-Traversal sind in der Palette nicht erlaubt"


def _ableton_search_roots() -> list[str]:
    roots: list[str] = []
    for key, fallback in (
        ("ProgramData", r"C:\ProgramData"),
        ("ProgramFiles", r"C:\Program Files"),
        ("ProgramFiles(x86)", r"C:\Program Files (x86)"),
        ("LOCALAPPDATA", ""),
    ):
        value = os.environ.get(key) or fallback
        if not value:
            continue
        roots.append(os.path.realpath(os.path.join(value, "Ableton")))
    return roots


def _is_within_root(path: str, root: str) -> bool:
    real_path = os.path.normcase(path)
    real_root = os.path.normcase(root)
    if real_path == real_root:
        return True
    prefix = real_root if real_root.endswith(os.sep) else real_root + os.sep
    return real_path.startswith(prefix)


def _bin_root() -> str:
    return os.path.realpath(os.path.join(str(AETHER_ROOT), "bin"))


def canonical_local_command(name: str) -> str | None:
    """Return the allowlisted command constant, never the raw caller string."""
    candidate = name.strip().strip('"')
    if not candidate or any(char not in SAFE_COMMAND_CHARS for char in candidate):
        return None
    for allowed in LOCAL_COMMANDS:
        if candidate == allowed:
            return allowed
    return None


def looks_like_path(prompt: str) -> bool:
    stripped = prompt.strip().strip('"')
    if not stripped:
        return False
    if ".." in stripped or "/" in stripped or "\\" in stripped:
        return True
    if os.path.isabs(stripped):
        return True
    return len(stripped) >= 2 and stripped[1] == ":"


def find_ableton_executable() -> str | None:
    matches: list[tuple[float, str]] = []
    for root in _ableton_search_roots():
        if not os.path.isdir(root):
            continue
        for dirpath, _dirnames, filenames in os.walk(root):
            real_dir = os.path.realpath(dirpath)
            if not _is_within_root(real_dir, root):
                continue
            for filename in filenames:
                lowered = filename.lower()
                if not (lowered.startswith("ableton live") and lowered.endswith(".exe")):
                    continue
                if "uninstall" in lowered:
                    continue
                full = os.path.realpath(os.path.join(real_dir, filename))
                if not _is_within_root(full, root) or not os.path.isfile(full):
                    continue
                try:
                    mtime = os.path.getmtime(full)
                except OSError:
                    continue
                matches.append((mtime, full))
    if not matches:
        return None
    matches.sort(key=lambda item: item[0], reverse=True)
    return matches[0][1]


def _repo_bin(name: str) -> str | None:
    canonical = canonical_local_command(name)
    if canonical is None:
        return None
    bin_root = _bin_root()
    candidate = os.path.realpath(os.path.join(bin_root, canonical))
    if not _is_within_root(candidate, bin_root):
        return None
    if os.path.isfile(candidate):
        return candidate
    return None


def script_kind(path: str) -> str:
    try:
        with open(path, encoding="utf-8", errors="ignore") as handle:
            first_line = handle.readline()
    except OSError:
        return "bash"
    if "python" in first_line.lower():
        return "python"
    return "bash"


def find_local_command(name: str) -> dict[str, str] | None:
    canonical = canonical_local_command(name)
    if canonical is None:
        return None
    repo = _repo_bin(canonical)
    if repo is not None:
        return {
            "kind": script_kind(repo),
            "command": canonical,
            "target": repo,
            "label": canonical,
        }
    found = shutil.which(canonical)
    if not found:
        return None
    resolved = os.path.realpath(found)
    if not os.path.isfile(resolved):
        return None
    return {
        "kind": "cli",
        "command": canonical,
        "target": resolved,
        "label": canonical,
    }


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

    if looks_like_path(prompt):
        return {"action": "invalid", "message": REJECTED_PATH_MESSAGE}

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
                "command": ABLETON_COMMAND,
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


def _allowed_launch_paths() -> dict[str, str]:
    allowed: dict[str, str] = {}
    for name in LOCAL_COMMANDS:
        found = find_local_command(name)
        if found:
            allowed[os.path.normcase(found["target"])] = found["target"]
    ableton = find_ableton_executable()
    if ableton:
        allowed[os.path.normcase(ableton)] = ableton
    return allowed


def _verified_launch_path(candidate: str) -> str | None:
    if not candidate or "\x00" in candidate:
        return None
    try:
        real = os.path.realpath(candidate)
    except OSError:
        return None
    if not os.path.isfile(real):
        return None
    return _allowed_launch_paths().get(os.path.normcase(real))


def _verified_bash() -> str | None:
    bash = working_bash()
    if not bash:
        return None
    if os.path.isabs(bash):
        resolved = os.path.realpath(bash)
        if os.path.isfile(resolved):
            return resolved
        return None
    if bash == "bash":
        return bash
    return None


def _popen_verified(command: list[str], cwd: str | None = None) -> None:
    subprocess.Popen(  # noqa: S603
        command,
        cwd=cwd,
        close_fds=os.name != "nt",
    )


def launch_target(target: str) -> None:
    verified = _verified_launch_path(target)
    if verified is None:
        raise PermissionError("launch target is not allowlisted")
    _popen_verified([verified], cwd=os.path.dirname(verified))


def _launch_local(local: dict[str, str]) -> None:
    kind = local["kind"]
    target = local["target"]
    verified = _verified_launch_path(target)
    if verified is None:
        raise PermissionError("launch target is not allowlisted")
    if kind == "python":
        _popen_verified([sys.executable, verified], cwd=str(AETHER_ROOT))
        return
    if kind == "bash":
        bash = _verified_bash()
        if bash is None:
            raise FileNotFoundError("bash")
        _popen_verified([bash, verified], cwd=str(AETHER_ROOT))
        return
    if kind == "cli":
        _popen_verified([verified])
        return
    launch_target(verified)


def launch_resolved(resolved: dict[str, Any]) -> None:
    raw_command = resolved.get("command")
    command = raw_command if isinstance(raw_command, str) else ""
    raw_target = resolved.get("target")
    supplied_target = raw_target if isinstance(raw_target, str) else ""

    canonical = canonical_local_command(command)
    if canonical is not None:
        local = find_local_command(canonical)
        if local is None:
            raise FileNotFoundError(canonical)
        if supplied_target:
            verified_supplied = _verified_launch_path(supplied_target)
            if verified_supplied is None or os.path.normcase(verified_supplied) != os.path.normcase(
                local["target"]
            ):
                raise PermissionError("launch target is not allowlisted")
        _launch_local(local)
        return

    if command == ABLETON_COMMAND or str(resolved.get("label") or "") == "Ableton Live":
        target = find_ableton_executable()
        if not target:
            raise FileNotFoundError("Ableton Live")
        if supplied_target:
            verified_supplied = _verified_launch_path(supplied_target)
            if verified_supplied is None or os.path.normcase(verified_supplied) != os.path.normcase(
                target
            ):
                raise PermissionError("launch target is not allowlisted")
        launch_target(target)
        return

    raise PermissionError("launch target is not allowlisted")
