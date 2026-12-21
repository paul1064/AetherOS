#!/usr/bin/env python3
# MIT License
"""Local swarm jobs and persistent sandboxed desk apps."""

from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import aether_core
from aether_runtime import working_bash

PROMPT_MAX_CHARS = 2000
APP_CSP = (
    "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
    "img-src data: blob:; media-src data: blob:; connect-src 'none'; "
    "form-action 'none'; base-uri 'none'; frame-ancestors 'self'"
)
SLUG_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
SEQUENCER_HINTS = ("sequencer", "909", "303", "step-seq", "step seq")
ACTIVE_JOB_STATES = {"queued", "running"}


def desk_data_dir() -> Path:
    override = os.environ.get("AETHER_DATA_DIR")
    if override:
        root = Path(override).expanduser().resolve()
    else:
        root = aether_core.AETHER_ROOT / "data"
    path = root / "desk"
    path.mkdir(parents=True, exist_ok=True)
    return path


def desk_apps_dir() -> Path:
    path = desk_data_dir() / "apps"
    path.mkdir(parents=True, exist_ok=True)
    return path


def valid_slug(slug: str) -> bool:
    if not slug or len(slug) > 80:
        return False
    if ".." in slug or "/" in slug or "\\" in slug:
        return False
    return SLUG_PATTERN.fullmatch(slug) is not None


def make_app_slug(prompt: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", prompt.lower()).strip("-")[:40].strip("-")
    if not base:
        base = "app"
    for _ in range(8):
        slug = f"{base}-{secrets.token_hex(3)}"
        if valid_slug(slug) and not (desk_apps_dir() / slug).exists():
            return slug
    return f"app-{secrets.token_hex(6)}"


def app_dir(slug: str) -> Path | None:
    if not valid_slug(slug):
        return None
    root = desk_apps_dir().resolve()
    path = (root / slug).resolve()
    if path != root and root not in path.parents:
        return None
    return path


def app_index(slug: str) -> Path | None:
    directory = app_dir(slug)
    if directory is None:
        return None
    return directory / "index.html"


def ollama_standby() -> bool:
    found = False
    for row in aether_core.fetch_agent_states():
        if str(row["agent_name"]) != "ollama":
            continue
        found = True
        desired = str(row["desired_state"])
        actual = str(row["actual_state"])
        if desired == "optional" and actual in {"standby", "offline", "stopped", "disabled"}:
            return True
    if not found and aether_core.is_live_mode():
        return True
    return False


def swarm_status() -> dict[str, Any]:
    standby = ollama_standby()
    bash_ok = working_bash() is not None
    message = "Swarm bereit"
    if standby:
        message = (
            "Ollama ist offline/standby. Offline-Fallback aktiv. "
            "Für lokale Modelle: aether setup --install-ollama"
        )
    return {
        "ollama": "standby" if standby else "ready",
        "offline": standby,
        "bash": "ready" if bash_ok else "missing",
        "message": message,
    }


def _wants_sequencer(prompt: str) -> bool:
    lowered = prompt.lower()
    return any(hint in lowered for hint in SEQUENCER_HINTS)


def _escape_html(text: str) -> str:
    return (
        text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
    )


def _tool_html(prompt: str) -> str:
    safe = _escape_html(prompt)
    return (
        "<!doctype html><html lang='de'><head><meta charset='utf-8' />"
        "<title>Aether Tool</title></head><body>"
        "<h1>Aether Tool</h1>"
        f"<p>{safe}</p>"
        "<p>Offline-Fallback. Kein Cloud-Modell verwendet.</p>"
        "</body></html>"
    )


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def write_app(prompt: str, slug: str, job_id: int, offline: bool) -> Path:
    directory = app_dir(slug)
    if directory is None:
        raise ValueError("invalid slug")
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / "index.html"
    kind = "sequencer" if _wants_sequencer(prompt) else "tool"
    if kind == "sequencer":
        source = aether_core.AETHER_ROOT / "desktop" / "desk" / "sequencer.html"
        target.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
        title = "Aether 909+303"
    else:
        target.write_text(_tool_html(prompt), encoding="utf-8")
        title = prompt[:80] or "Aether Tool"
    manifest = {
        "slug": slug,
        "title": title,
        "prompt": prompt,
        "kind": kind,
        "job_id": job_id,
        "offline": offline,
        "created_at": _utc_now(),
        "artifact": str(target),
    }
    (directory / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return target


def list_apps() -> list[dict[str, Any]]:
    apps: list[dict[str, Any]] = []
    root = desk_apps_dir()
    for child in sorted(root.iterdir(), key=lambda item: item.name):
        if not child.is_dir() or not valid_slug(child.name):
            continue
        manifest_path = child / "manifest.json"
        index_path = child / "index.html"
        if not manifest_path.is_file() or not index_path.is_file():
            continue
        try:
            payload = json.loads(manifest_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        if not isinstance(payload, dict):
            continue
        payload["slug"] = child.name
        payload["url"] = f"/desk/apps/{child.name}/index.html"
        apps.append(payload)
    apps.sort(key=lambda item: str(item.get("created_at", "")), reverse=True)
    return apps


def read_app_html(slug: str) -> str | None:
    path = app_index(slug)
    if path is None or not path.is_file():
        return None
    resolved = path.resolve()
    root = desk_apps_dir().resolve()
    if root not in resolved.parents:
        return None
    return resolved.read_text(encoding="utf-8")


def read_manifest(slug: str) -> dict[str, Any] | None:
    directory = app_dir(slug)
    if directory is None:
        return None
    manifest_path = directory / "manifest.json"
    if not manifest_path.is_file():
        return None
    try:
        payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, dict):
        return None
    payload["slug"] = slug
    payload["url"] = f"/desk/apps/{slug}/index.html"
    return payload


def delete_app(slug: str) -> bool:
    directory = app_dir(slug)
    if directory is None or not directory.is_dir():
        return False
    shutil.rmtree(directory)
    return True


def slug_from_output(output_path: str) -> str:
    path = Path(output_path)
    if path.name != "index.html":
        return ""
    if path.parent.parent.name != "apps":
        return ""
    if valid_slug(path.parent.name):
        return path.parent.name
    return ""


def job_runtime_seconds(row: dict[str, Any]) -> float:
    started = str(row.get("ts") or "")
    try:
        started_dt = datetime.fromisoformat(started.replace(" ", "T").replace("Z", "+00:00"))
        if started_dt.tzinfo is None:
            started_dt = started_dt.replace(tzinfo=timezone.utc)
        return max(0.0, time.time() - started_dt.timestamp())
    except ValueError:
        return 0.0


def serialize_job(row: Any) -> dict[str, Any]:
    payload = dict(row)
    slug = slug_from_output(str(payload.get("output_path") or ""))
    payload["slug"] = slug
    payload["app_url"] = f"/desk/apps/{slug}/index.html" if slug else ""
    payload["runtime_sec"] = round(job_runtime_seconds(payload), 1)
    payload["active"] = str(payload.get("status") or "") in ACTIVE_JOB_STATES
    return payload


def run_swarm_job(prompt: str) -> dict[str, Any]:
    if len(prompt) > PROMPT_MAX_CHARS:
        raise ValueError("Prompt zu lang (max. 2000 Zeichen)")
    status = swarm_status()
    job_id = aether_core.create_meta_job(
        name="desk-swarm",
        role="builder",
        prompt=prompt,
        image_name="",
        notes=status["message"],
    )
    aether_core.update_meta_job(job_id, "running")
    slug = make_app_slug(prompt)
    try:
        artifact = write_app(prompt, slug, job_id, bool(status["offline"]))
    except Exception as exc:
        aether_core.update_meta_job(job_id, "failed", notes=str(exc))
        return {
            "action": "swarm",
            "job_id": job_id,
            "status": "failed",
            "offline": status["offline"],
            "open": False,
            "message": f"Swarm-Job {job_id} fehlgeschlagen.",
        }
    aether_core.update_meta_job(
        job_id,
        "completed",
        output_path=str(artifact),
        notes=status["message"],
    )
    app_url = f"/desk/apps/{slug}/index.html"
    return {
        "action": "swarm",
        "job_id": job_id,
        "slug": slug,
        "status": "completed",
        "offline": status["offline"],
        "artifact_url": app_url,
        "app_url": app_url,
        "open": True,
        "setup_hint": "aether setup --install-ollama" if status["offline"] else "",
        "message": (
            f"{status['message']} Artefakt {slug} ist bereit."
            if status["offline"]
            else f"Swarm-Job {job_id} fertig. Artefakt bereit."
        ),
    }


def retry_swarm_job(job_id: int) -> dict[str, Any]:
    row = aether_core.fetch_meta_job(job_id)
    if row is None:
        raise KeyError(job_id)
    prompt = str(row["prompt"])
    return run_swarm_job(prompt)


def artifact_html(job_id: int) -> str | None:
    row = aether_core.fetch_meta_job(job_id)
    if row is None:
        return None
    slug = slug_from_output(str(row["output_path"] or ""))
    if not slug:
        return None
    return read_app_html(slug)
