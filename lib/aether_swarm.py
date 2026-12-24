#!/usr/bin/env python3
# MIT License
"""Local swarm jobs and persistent sandboxed desk apps."""

from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import socket
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import aether_core
from aether_runtime import working_bash

PROMPT_MAX_CHARS = 2000
APP_CSP = (
    "sandbox allow-scripts allow-downloads; "
    "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
    "img-src data: blob:; media-src data: blob:; connect-src 'none'; "
    "form-action 'none'; base-uri 'none'; frame-ancestors 'self'"
)
SLUG_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
SEQUENCER_HINTS = ("sequencer", "909", "303", "step-seq", "step seq")
ACTIVE_JOB_STATES = {"queued", "running"}
GEMINI_TIMEOUT_SEC = 45
GEMINI_PROBE_TIMEOUT_SEC = 4
# Official replacement for deprecated gemini-2.5-flash (Google AI docs, Dec 2026).
# Free-tier input/output for this model is listed as free of charge.
DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
GEMINI_API_HOST = "generativelanguage.googleapis.com"
GEMINI_KEY_MAX_CHARS = 256
GEMINI_KEY_FILE_MODE = 0o600
GEMINI_STUDIO_URL = "https://aistudio.google.com/apikey"

GEMINI_MESSAGES = {
    "no_key": "Kein Gemini-Schlüssel gesetzt. Ohne Schlüssel bleibt der Offline-Fallback aktiv.",
    "key_set": "Gemini-Schlüssel ist gesetzt. Prompts gehen an Google.",
    "key_rejected": "Gemini-Schlüssel wurde abgelehnt. Bitte einen gültigen Schlüssel eintragen.",
    "no_internet": "Kein Internet. Gemini ist gerade nicht erreichbar.",
    "quota": "Gemini-Kontingent ist aufgebraucht. Später erneut versuchen.",
    "model_unavailable": "Das Gemini-Modell ist nicht verfügbar.",
    "unusable": (
        "Gemini lieferte keine brauchbare App. Es wurde kein Ersatz als Gemini-App ausgegeben."
    ),
    "persist_denied": (
        "Dauerhaftes Speichern geht nur nach ausdrücklicher Wahl und mit USB-Persistenz. "
        "Ohne Persistenz ist der Schlüssel nach dem Neustart weg."
    ),
    "persist_warning": (
        "Warnung: Dauerhaft speichern legt den Schlüssel auf dem USB-Stick ab. "
        "Jeder mit Zugriff auf den Stick kann ihn lesen."
    ),
}


class GeminiError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


_GEMINI_LAST_STATE = "no_key"
_INTERNET_CACHE: tuple[float, bool] | None = None
INTERNET_CACHE_SEC = 8.0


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


def _read_dotenv_value(name: str) -> str:
    env_path = aether_core.AETHER_ROOT / ".env"
    if not env_path.is_file():
        return ""
    try:
        lines = env_path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return ""
    prefix = f"{name}="
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#") or not line.startswith(prefix):
            continue
        return line[len(prefix) :].strip().strip('"').strip("'")
    return ""


def _runtime_root() -> Path:
    override = os.environ.get("AETHER_RUNTIME_DIR")
    if override:
        path = Path(override).expanduser().resolve()
    else:
        path = Path(aether_core.load_config().raw["runtime"]["state_dir"]).parent
    path.mkdir(parents=True, exist_ok=True)
    return path


def _data_root() -> Path:
    override = os.environ.get("AETHER_DATA_DIR")
    if override:
        path = Path(override).expanduser().resolve()
    else:
        path = aether_core.AETHER_ROOT / "data"
    path.mkdir(parents=True, exist_ok=True)
    return path


def gemini_session_key_path() -> Path:
    return _runtime_root() / "gemini.key"


def gemini_persistent_key_path() -> Path:
    return _data_root() / "gemini.key"


def live_persistence_available() -> bool:
    try:
        cmdline = Path("/proc/cmdline").read_text(encoding="utf-8", errors="ignore")
    except OSError:
        cmdline = ""
    tokens = cmdline.split()
    if "persistence" in tokens:
        return True
    return Path("/run/live/persistence").exists() or Path("/lib/live/mount/persistence").is_dir()


def _read_key_file(path: Path) -> str:
    if not path.is_file():
        return ""
    try:
        value = path.read_text(encoding="utf-8").strip()
    except OSError:
        return ""
    return value


def _write_key_file(path: Path, key: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, GEMINI_KEY_FILE_MODE)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(f"{key}\n")
    os.chmod(path, GEMINI_KEY_FILE_MODE)


def _delete_key_file(path: Path) -> None:
    try:
        if path.is_file():
            path.unlink()
    except OSError:
        return


def _env_gemini_key() -> str:
    for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
        value = os.environ.get(name, "").strip() or _read_dotenv_value(name)
        if value:
            return value
    return ""


def gemini_key_source() -> str:
    if _read_key_file(gemini_session_key_path()):
        return "session"
    if _read_key_file(gemini_persistent_key_path()):
        return "persistent"
    if _env_gemini_key():
        return "environment"
    return "none"


def gemini_api_key() -> str:
    session = _read_key_file(gemini_session_key_path())
    if session:
        return session
    persistent = _read_key_file(gemini_persistent_key_path())
    if persistent:
        return persistent
    return _env_gemini_key()


def gemini_model_name() -> str:
    return os.environ.get("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL


def gemini_enabled() -> bool:
    return bool(gemini_api_key())


def _set_gemini_state(state: str) -> None:
    global _GEMINI_LAST_STATE
    _GEMINI_LAST_STATE = state


def internet_available(force: bool = False) -> bool:
    global _INTERNET_CACHE
    now = time.time()
    if not force and _INTERNET_CACHE is not None:
        cached_at, cached_value = _INTERNET_CACHE
        if now - cached_at < INTERNET_CACHE_SEC:
            return cached_value
    try:
        with socket.create_connection((GEMINI_API_HOST, 443), timeout=GEMINI_PROBE_TIMEOUT_SEC):
            online = True
    except OSError:
        online = False
    _INTERNET_CACHE = (now, online)
    return online


def _redact_secret(text: str, key: str) -> str:
    if not text:
        return ""
    redacted = text
    if key:
        redacted = redacted.replace(key, "[redacted]")
    return redacted


def _classify_gemini_http(status: int, body: str) -> GeminiError:
    lowered = body.lower()
    if status in {401, 403} or "api_key_invalid" in lowered or "unauthenticated" in lowered:
        _set_gemini_state("key_rejected")
        return GeminiError("key_rejected", GEMINI_MESSAGES["key_rejected"])
    if status == 429 or "resource_exhausted" in lowered or "quota" in lowered:
        return GeminiError("quota", GEMINI_MESSAGES["quota"])
    if status == 404 or "not found" in lowered or "not_found" in lowered:
        return GeminiError("model_unavailable", GEMINI_MESSAGES["model_unavailable"])
    if "permission_denied" in lowered:
        _set_gemini_state("key_rejected")
        return GeminiError("key_rejected", GEMINI_MESSAGES["key_rejected"])
    return GeminiError("unusable", GEMINI_MESSAGES["unusable"])


def _gemini_http(
    url: str,
    key: str,
    payload: bytes | None = None,
    timeout: int = GEMINI_TIMEOUT_SEC,
) -> dict[str, Any]:
    headers = {"x-goog-api-key": key}
    if payload is not None:
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(
        url,
        data=payload,
        headers=headers,
        method="POST" if payload is not None else "GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        try:
            body = exc.read().decode("utf-8", errors="replace")
        except OSError:
            body = ""
        raise _classify_gemini_http(int(exc.code), _redact_secret(body, key)) from None
    except (urllib.error.URLError, TimeoutError, OSError):
        _set_gemini_state("no_internet")
        raise GeminiError("no_internet", GEMINI_MESSAGES["no_internet"]) from None
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise GeminiError("unusable", GEMINI_MESSAGES["unusable"]) from exc
    if not isinstance(parsed, dict):
        raise GeminiError("unusable", GEMINI_MESSAGES["unusable"])
    return parsed


def verify_gemini_key(key: str) -> None:
    model = gemini_model_name()
    url = f"https://{GEMINI_API_HOST}/v1beta/models/{model}"
    _gemini_http(url, key, timeout=GEMINI_PROBE_TIMEOUT_SEC + 6)
    _set_gemini_state("key_set")


def gemini_public_status(probe: bool = False) -> dict[str, Any]:
    key = gemini_api_key()
    source = gemini_key_source()
    persist_ok = live_persistence_available() or not aether_core.is_live_mode()
    if probe or key:
        online = internet_available(force=probe)
    else:
        online = False
    if not key:
        state = "key_rejected" if _GEMINI_LAST_STATE == "key_rejected" else "no_key"
    elif not online:
        state = "no_internet"
        _set_gemini_state(state)
    elif _GEMINI_LAST_STATE == "key_rejected":
        state = "key_rejected"
    else:
        state = "key_set"
        if probe:
            try:
                verify_gemini_key(key)
                state = "key_set"
            except GeminiError as exc:
                state = exc.code if exc.code in GEMINI_MESSAGES else "key_rejected"
    message = GEMINI_MESSAGES.get(state, GEMINI_MESSAGES["no_key"])
    if state == "key_set" and source == "session":
        message = "Gemini-Schlüssel ist gesetzt (nur diese Sitzung). Prompts gehen an Google."
    elif state == "key_set" and source == "persistent":
        message = "Gemini-Schlüssel ist dauerhaft gespeichert. Prompts gehen an Google."
    return {
        "state": state,
        "storage": source,
        "persistent_allowed": persist_ok,
        "online": online,
        "model": gemini_model_name(),
        "studio_url": GEMINI_STUDIO_URL,
        "studio_host": "aistudio.google.com/apikey",
        "message": message,
        "privacy": "Wenn ein Schlüssel gesetzt ist, gehen deine Prompts an Google.",
        "wifi_hint": (
            "Für Gemini brauchst du Internet. Super+Eingabe öffnet ein Terminal, "
            "dann nmtui starten und das WLAN wählen."
        ),
        "persist_warning": GEMINI_MESSAGES["persist_warning"],
    }


def save_gemini_key(raw_key: str, persist: bool = False, verify: bool = True) -> dict[str, Any]:
    key = raw_key.strip()
    if not key:
        raise GeminiError("no_key", "Bitte einen Gemini-Schlüssel eintragen.")
    if len(key) > GEMINI_KEY_MAX_CHARS:
        raise GeminiError("key_rejected", "Der Schlüssel ist zu lang.")
    persist_ok = live_persistence_available() or not aether_core.is_live_mode()
    if persist and not persist_ok:
        raise GeminiError("persist_denied", GEMINI_MESSAGES["persist_denied"])
    online = internet_available()
    if verify and online:
        verify_gemini_key(key)
    elif verify and not online:
        _set_gemini_state("no_internet")
    else:
        _set_gemini_state("key_set")
    _write_key_file(gemini_session_key_path(), key)
    if persist:
        _write_key_file(gemini_persistent_key_path(), key)
    else:
        _delete_key_file(gemini_persistent_key_path())
    status = gemini_public_status(probe=False)
    if verify and not online:
        status["state"] = "no_internet"
        status["message"] = (
            "Schlüssel gespeichert, aber es gibt kein Internet. "
            "Gemini kann erst mit Verbindung genutzt werden."
        )
    elif verify and online:
        status["state"] = "key_set"
        status["message"] = GEMINI_MESSAGES["key_set"]
    return status


def clear_gemini_key() -> dict[str, Any]:
    _delete_key_file(gemini_session_key_path())
    _delete_key_file(gemini_persistent_key_path())
    _set_gemini_state("no_key")
    return gemini_public_status(probe=False)


def swarm_status() -> dict[str, Any]:
    standby = ollama_standby()
    bash_ok = working_bash() is not None
    gemini = gemini_enabled()
    gemini_info = gemini_public_status(probe=False)
    gemini_ready = gemini and gemini_info["state"] == "key_set"
    offline = standby and not gemini_ready
    message = "Swarm bereit"
    if gemini_ready:
        message = "Swarm bereit. Gemini erzeugt die App. Die Prompts gehen an Google."
    elif gemini and gemini_info["state"] != "key_set":
        message = str(gemini_info["message"])
    elif standby:
        message = (
            "Ollama ist offline/standby. Offline-Fallback aktiv. "
            "Für lokale Modelle: aether setup --install-ollama"
        )
    elif not gemini:
        message = "Swarm bereit. Ohne Gemini-Schlüssel gilt der lokale Fallback."
    return {
        "ollama": "standby" if standby else "ready",
        "gemini": gemini_info["state"] if gemini else "off",
        "gemini_status": gemini_info,
        "offline": offline,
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


def extract_html_document(text: str) -> str | None:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:html)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
        cleaned = cleaned.strip()
    lowered = cleaned.lower()
    if "<html" not in lowered and "<!doctype html" not in lowered:
        return None
    if re.search(r"""<(?:script|link|img|iframe)[^>]+(?:src|href)\s*=\s*['"]https?://""", lowered):
        return None
    return cleaned


def gemini_generate_html(prompt: str) -> str | None:
    key = gemini_api_key()
    if not key:
        return None
    if not internet_available(force=True):
        _set_gemini_state("no_internet")
        raise GeminiError("no_internet", GEMINI_MESSAGES["no_internet"])
    model = gemini_model_name()
    instruction = (
        "Return only one complete offline HTML document. "
        "Inline CSS and JavaScript only. No external URLs, CDNs, fonts, or network calls. "
        "The app must work as a single file. User request:\n"
        f"{prompt}"
    )
    payload = json.dumps(
        {"contents": [{"parts": [{"text": instruction}]}]},
    ).encode("utf-8")
    url = f"https://{GEMINI_API_HOST}/v1beta/models/{model}:generateContent"
    body = _gemini_http(url, key, payload=payload, timeout=GEMINI_TIMEOUT_SEC)
    try:
        parts = body["candidates"][0]["content"]["parts"]
        text = "".join(str(part.get("text") or "") for part in parts if isinstance(part, dict))
    except (KeyError, IndexError, TypeError):
        raise GeminiError("unusable", GEMINI_MESSAGES["unusable"]) from None
    html = extract_html_document(text)
    if not html:
        raise GeminiError("unusable", GEMINI_MESSAGES["unusable"])
    _set_gemini_state("key_set")
    return html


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
    generated = gemini_generate_html(prompt) if gemini_enabled() else None
    if generated:
        target.write_text(generated, encoding="utf-8")
        kind = "gemini"
        title = prompt[:80] or "Aether App"
    elif gemini_enabled():
        raise GeminiError("unusable", GEMINI_MESSAGES["unusable"])
    elif _wants_sequencer(prompt):
        source = aether_core.AETHER_ROOT / "desktop" / "desk" / "sequencer.html"
        target.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
        kind = "sequencer"
        title = "Aether 909+303"
    else:
        target.write_text(_tool_html(prompt), encoding="utf-8")
        kind = "tool"
        title = prompt[:80] or "Aether Tool"
    manifest = {
        "slug": slug,
        "title": title,
        "prompt": prompt,
        "kind": kind,
        "job_id": job_id,
        "offline": offline,
        "builder": "gemini" if kind == "gemini" else "fallback",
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
    except GeminiError as exc:
        aether_core.update_meta_job(job_id, "failed", notes=exc.message)
        return {
            "action": "swarm",
            "job_id": job_id,
            "status": "failed",
            "offline": status["offline"],
            "gemini": exc.code,
            "builder": "gemini",
            "open": False,
            "message": exc.message,
        }
    except Exception as exc:
        safe_notes = _redact_secret(str(exc), gemini_api_key())
        aether_core.update_meta_job(job_id, "failed", notes=safe_notes)
        return {
            "action": "swarm",
            "job_id": job_id,
            "status": "failed",
            "offline": status["offline"],
            "open": False,
            "message": f"Swarm-Job {job_id} fehlgeschlagen.",
        }
    manifest = read_manifest(slug) or {}
    builder = str(manifest.get("builder") or "fallback")
    kind = str(manifest.get("kind") or "tool")
    if builder == "gemini":
        done_message = f"Gemini hat die App gebaut. Artefakt {slug} ist bereit."
    elif kind == "sequencer":
        done_message = f"{status['message']} Sequencer {slug} ist bereit."
    else:
        done_message = (
            f"Kein Gemini-Bau. Offline-Fallback hat eine Platzhalterseite erzeugt. "
            f"Artefakt {slug} ist bereit."
        )
    aether_core.update_meta_job(
        job_id,
        "completed",
        output_path=str(artifact),
        notes=done_message,
    )
    app_url = f"/desk/apps/{slug}/index.html"
    return {
        "action": "swarm",
        "job_id": job_id,
        "slug": slug,
        "status": "completed",
        "offline": status["offline"],
        "gemini": status.get("gemini", "off"),
        "builder": builder,
        "kind": kind,
        "artifact_url": app_url,
        "app_url": app_url,
        "open": True,
        "setup_hint": "aether setup --install-ollama" if status["offline"] else "",
        "message": done_message,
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
