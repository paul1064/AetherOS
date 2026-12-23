#!/usr/bin/env python3
# MIT License

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path


def _bash_candidates() -> list[str]:
    candidates: list[str] = []
    which = shutil.which("bash")
    if which:
        candidates.append(which)
    if os.name == "nt":
        program_files = Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
        program_files_x86 = Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"))
        candidates.extend(
            [
                str(program_files / "Git" / "bin" / "bash.exe"),
                str(program_files_x86 / "Git" / "bin" / "bash.exe"),
            ]
        )
    seen: set[str] = set()
    unique: list[str] = []
    for candidate in candidates:
        key = os.path.normcase(os.path.abspath(candidate))
        if key in seen:
            continue
        seen.add(key)
        unique.append(candidate)
    return unique


def working_bash() -> str | None:
    """Return a bash executable that can actually run commands, or None."""
    for candidate in _bash_candidates():
        path = Path(candidate)
        if not path.exists():
            continue
        try:
            proc = subprocess.run(
                [str(path), "-lc", "echo aether-bash-ok"],
                capture_output=True,
                text=True,
                timeout=8,
            )
        except (OSError, subprocess.TimeoutExpired):
            continue
        if proc.returncode == 0 and "aether-bash-ok" in (proc.stdout or ""):
            return str(path)
    return None
