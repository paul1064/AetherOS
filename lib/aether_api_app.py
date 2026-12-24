#!/usr/bin/env python3
# MIT License

from __future__ import annotations

import hmac
import json
import os
import secrets
import subprocess
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, cast

from aether_core import (
    AETHER_ROOT,
    approve_proposal,
    create_meta_job,
    emit_event,
    fetch_agent_states,
    fetch_meta_job,
    fetch_meta_jobs,
    fetch_model,
    fetch_proposal,
    is_live_mode,
    latest_plan,
    latest_proposal,
    latest_resource_sample,
    list_entities,
    list_governance_profiles,
    list_models,
    load_config,
    load_memory_graph,
    propose_command,
    recent_audit,
    recent_events,
    recent_long_term_memories,
    recent_remediations,
    recent_system_events,
    reject_proposal,
    search_long_term_memory,
    update_governance_profile,
    vector_backend_name,
)
from aether_desk import load_desk_html
from aether_palette import launch_resolved, preview_palette_command, resolve_palette_command
from aether_swarm import (
    APP_CSP,
    PROMPT_MAX_CHARS,
    GeminiError,
    artifact_html,
    clear_gemini_key,
    delete_app,
    gemini_public_status,
    list_apps,
    read_app_html,
    read_manifest,
    retry_swarm_job,
    run_swarm_job,
    save_gemini_key,
    serialize_job,
    swarm_status,
    valid_slug,
)
from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel


def api_token_path() -> Path:
    state_dir = Path(load_config().raw["runtime"]["state_dir"])
    return state_dir / "api.token"


def ensure_api_token() -> str:
    token_path = api_token_path()
    token_path.parent.mkdir(parents=True, exist_ok=True)
    if token_path.exists():
        existing = token_path.read_text(encoding="utf-8").strip()
        if existing:
            os.chmod(token_path, 0o600)
            return existing

    token = secrets.token_hex(32)
    fd = os.open(
        str(token_path),
        os.O_WRONLY | os.O_CREAT | os.O_TRUNC,
        0o600,
    )
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(f"{token}\n")
    os.chmod(token_path, 0o600)
    return token


def require_api_token(
    authorization: str | None = Header(default=None),
    x_aether_token: str | None = Header(default=None),
) -> None:
    expected = ensure_api_token()
    provided = ""
    if authorization and authorization.lower().startswith("bearer "):
        provided = authorization[7:].strip()
    elif x_aether_token:
        provided = x_aether_token.strip()

    if not provided or not hmac.compare_digest(
        provided.encode("utf-8"),
        expected.encode("utf-8"),
    ):
        raise HTTPException(status_code=401, detail="Invalid or missing API token")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_api_token()
    yield


def _project_version() -> str:
    version_path = AETHER_ROOT / "VERSION"
    if version_path.is_file():
        value = version_path.read_text(encoding="utf-8").strip()
        if value:
            return value
    return "0.13.0.0.1"


app = FastAPI(title="AetherOS Local Control API", version=_project_version(), lifespan=lifespan)

LOOPBACK_HOSTS = {"127.0.0.1", "::1", "localhost", "testclient"}
DESK_ORIGINS = {
    "http://127.0.0.1:8011",
    "http://localhost:8011",
    "http://[::1]:8011",
}


class SubmitPromptRequest(BaseModel):
    text: str


class GeminiKeyRequest(BaseModel):
    key: str
    persist: bool = False


class NoteRequest(BaseModel):
    note: str = ""


class SpeechRequest(BaseModel):
    audio_path: str


class MetaJobRequest(BaseModel):
    name: str = "subagent-job"
    role: str = "general"
    prompt: str
    image_name: str = ""
    notes: str = ""


class MemorySearchRequest(BaseModel):
    query: str


class GovernanceProfileRequest(BaseModel):
    source_name: str
    capability_profile: str


class ModelPullRequest(BaseModel):
    model_name: str


def row_to_dict(row: Any) -> dict[str, Any] | None:
    return dict(row) if row is not None else None


def run_python_bin(script_name: str, *args: str, timeout: int) -> subprocess.CompletedProcess[str]:
    script = AETHER_ROOT / "bin" / script_name
    return subprocess.run(
        [sys.executable, str(script), *args],
        text=True,
        capture_output=True,
        timeout=timeout,
    )


@app.get("/", response_class=HTMLResponse)
def dashboard() -> str:
    return load_desk_html()


@app.get("/local/desk-session")
def desk_session(request: Request) -> dict[str, str]:
    host = request.client.host if request.client else ""
    if host not in LOOPBACK_HOSTS:
        raise HTTPException(status_code=403, detail="Desk session is loopback-only")
    return {
        "token": ensure_api_token(),
        "mode": "live" if is_live_mode() else "host",
    }


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {
        "status": "ok",
        "mode": "live" if is_live_mode() else "host",
        "vector_backend": vector_backend_name(),
    }


@app.get("/status")
def status() -> dict[str, Any]:
    return {
        "agents": [dict(row) for row in fetch_agent_states()],
        "latest_plan": latest_plan(),
        "latest_proposal": row_to_dict(latest_proposal()),
        "latest_resource_sample": row_to_dict(latest_resource_sample()),
        "recent_remediations": [dict(row) for row in recent_remediations()],
        "recent_system_events": [dict(row) for row in recent_system_events()],
        "recent_events": [dict(row) for row in recent_events(10)],
    }


@app.post("/shell/submit", dependencies=[Depends(require_api_token)])
def shell_submit(request: SubmitPromptRequest) -> dict[str, str]:
    emit_event("user.prompt.received", "aether-api", {"text": request.text})
    return {"status": "queued", "text": request.text}


def _reject_long_prompt(text: str) -> None:
    if len(text) > PROMPT_MAX_CHARS:
        raise HTTPException(status_code=400, detail="Prompt zu lang (max. 2000 Zeichen)")


def _app_html_response(html: str) -> HTMLResponse:
    return HTMLResponse(
        html,
        headers={
            "Content-Security-Policy": APP_CSP,
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
            "Cross-Origin-Resource-Policy": "same-origin",
        },
    )


def _origin_allowed(value: str) -> bool:
    trimmed = value.strip().rstrip("/")
    if trimmed in DESK_ORIGINS:
        return True
    return any(trimmed.startswith(origin + "/") for origin in DESK_ORIGINS)


def require_desk_browser(request: Request) -> None:
    host = request.client.host if request.client else ""
    if host not in LOOPBACK_HOSTS:
        raise HTTPException(status_code=403, detail="Desk endpoint is loopback-only")
    fetch_site = (request.headers.get("sec-fetch-site") or "").strip().lower()
    if fetch_site in {"cross-site", "same-site"}:
        raise HTTPException(status_code=403, detail="Anfrage von einer anderen Website abgelehnt")
    origin = request.headers.get("origin")
    if origin and not _origin_allowed(origin):
        raise HTTPException(status_code=403, detail="Anfrage von einer anderen Website abgelehnt")
    referer = request.headers.get("referer")
    if referer and not _origin_allowed(referer):
        raise HTTPException(status_code=403, detail="Anfrage von einer anderen Website abgelehnt")


def require_desk_mutation(
    request: Request,
    authorization: str | None = Header(default=None),
    x_aether_token: str | None = Header(default=None),
    x_aether_desk: str | None = Header(default=None),
) -> None:
    require_api_token(authorization=authorization, x_aether_token=x_aether_token)
    require_desk_browser(request)
    if (x_aether_desk or "").strip() != "1":
        raise HTTPException(status_code=403, detail="Desk-Header fehlt")


@app.get("/local/palette/preview")
def palette_preview(text: str = Query(default="")) -> dict[str, Any]:
    _reject_long_prompt(text)
    return preview_palette_command(text)


@app.post("/local/palette", dependencies=[Depends(require_api_token)])
def palette_submit(request: SubmitPromptRequest) -> dict[str, Any]:
    _reject_long_prompt(request.text)
    resolved = resolve_palette_command(request.text)
    action = str(resolved.get("action"))
    if action == "invalid":
        raise HTTPException(status_code=400, detail=str(resolved.get("message")))
    if action == "launch":
        launch_resolved(resolved)
        emit_event(
            "palette.launch",
            "aether-api",
            {"label": resolved.get("label"), "text": request.text},
        )
    elif action == "proposal":
        proposal_id = propose_command(
            source="aether-desk",
            user_input=request.text,
            proposed_command=str(resolved.get("command") or request.text),
            reason="Desk palette requires approval before shell execution",
            needs_confirmation=True,
        )
        resolved["proposal_id"] = proposal_id
        resolved["open"] = False
        emit_event(
            "palette.proposal",
            "aether-api",
            {"proposal_id": proposal_id, "text": request.text},
        )
    elif action == "swarm":
        emit_event("user.prompt.received", "aether-api", {"text": request.text})
        swarm = run_swarm_job(request.text.strip())
        resolved.update(swarm)
    return resolved


@app.get("/local/swarm")
def local_swarm() -> dict[str, Any]:
    payload = swarm_status()
    jobs = [serialize_job(row) for row in fetch_meta_jobs(limit=20)]
    payload["jobs"] = jobs
    payload["active_jobs"] = sum(1 for job in jobs if job.get("active"))
    payload["apps"] = list_apps()
    return payload


@app.get("/local/gemini")
def local_gemini_status(request: Request) -> dict[str, Any]:
    require_desk_browser(request)
    return gemini_public_status(probe=False)


@app.post("/local/gemini/key", dependencies=[Depends(require_desk_mutation)])
def local_gemini_save(payload: GeminiKeyRequest) -> dict[str, Any]:
    try:
        return save_gemini_key(payload.key, persist=payload.persist, verify=True)
    except GeminiError as exc:
        status = 400 if exc.code in {"no_key", "persist_denied"} else 403
        if exc.code == "no_internet":
            status = 503
        raise HTTPException(status_code=status, detail=exc.message) from exc


@app.delete("/local/gemini/key", dependencies=[Depends(require_desk_mutation)])
def local_gemini_delete() -> dict[str, Any]:
    return clear_gemini_key()


@app.post("/local/swarm/retry/{job_id}", dependencies=[Depends(require_api_token)])
def local_swarm_retry(job_id: int) -> dict[str, Any]:
    try:
        return retry_swarm_job(job_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Job not found") from exc


@app.get("/local/artifacts/{job_id}")
def local_artifact(job_id: int) -> HTMLResponse:
    html = artifact_html(job_id)
    if html is None:
        raise HTTPException(status_code=404, detail="Artifact not found")
    return _app_html_response(html)


@app.get("/desk/apps")
def desk_apps() -> dict[str, Any]:
    return {"apps": list_apps()}


@app.get("/desk/apps/{slug}/index.html")
def desk_app_index(slug: str) -> HTMLResponse:
    if not valid_slug(slug):
        raise HTTPException(status_code=400, detail="Invalid slug")
    html = read_app_html(slug)
    if html is None:
        raise HTTPException(status_code=404, detail="App not found")
    return _app_html_response(html)


@app.get("/desk/apps/{slug}/export")
def desk_app_export(slug: str) -> Response:
    if not valid_slug(slug):
        raise HTTPException(status_code=400, detail="Invalid slug")
    html = read_app_html(slug)
    manifest = read_manifest(slug)
    if html is None or manifest is None:
        raise HTTPException(status_code=404, detail="App not found")
    filename = f"{slug}.html"
    return Response(
        content=html,
        media_type="text/html; charset=utf-8",
        headers={
            "Content-Security-Policy": APP_CSP,
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@app.delete("/desk/apps/{slug}", dependencies=[Depends(require_api_token)])
def desk_app_delete(slug: str) -> dict[str, str]:
    if not valid_slug(slug):
        raise HTTPException(status_code=400, detail="Invalid slug")
    if not delete_app(slug):
        raise HTTPException(status_code=404, detail="App not found")
    return {"status": "deleted", "slug": slug}


@app.get("/plans/latest")
def plans_latest() -> dict[str, Any]:
    plan = latest_plan()
    if not plan:
        raise HTTPException(status_code=404, detail="No plan available")
    return plan


@app.get("/proposals/latest")
def proposals_latest() -> dict[str, Any]:
    proposal = latest_proposal()
    if proposal is None:
        raise HTTPException(status_code=404, detail="No proposal available")
    return dict(proposal)


@app.get("/proposals/{proposal_id}")
def proposal_get(proposal_id: int) -> dict[str, Any]:
    proposal = fetch_proposal(proposal_id)
    if proposal is None:
        raise HTTPException(status_code=404, detail="Proposal not found")
    return dict(proposal)


@app.post(
    "/proposals/{proposal_id}/approve",
    dependencies=[Depends(require_api_token)],
)
def proposal_approve(proposal_id: int, request: NoteRequest) -> dict[str, Any]:
    if not approve_proposal(proposal_id, request.note):
        raise HTTPException(status_code=404, detail="Proposal not found")
    event_data = {"proposal_id": proposal_id, "note": request.note}
    emit_event("proposal.approved", "aether-api", event_data)
    return {"status": "approved", "proposal_id": proposal_id}


@app.post(
    "/proposals/{proposal_id}/reject",
    dependencies=[Depends(require_api_token)],
)
def proposal_reject(proposal_id: int, request: NoteRequest) -> dict[str, Any]:
    if not reject_proposal(proposal_id, request.note):
        raise HTTPException(status_code=404, detail="Proposal not found")
    event_data = {"proposal_id": proposal_id, "note": request.note}
    emit_event("proposal.rejected", "aether-api", event_data)
    return {"status": "rejected", "proposal_id": proposal_id}


@app.post(
    "/multimodal/screenshot",
    dependencies=[Depends(require_api_token)],
)
def multimodal_screenshot() -> dict[str, Any]:
    result = run_python_bin("aether-screenshot", timeout=120)
    output = (result.stdout + "\n" + result.stderr).strip()
    if result.returncode != 0:
        error_detail = output or "screenshot failed"
        raise HTTPException(status_code=500, detail=error_detail)
    return {"status": "ok", "output": output}


@app.post("/multimodal/stt", dependencies=[Depends(require_api_token)])
def multimodal_stt(request: SpeechRequest) -> dict[str, Any]:
    result = run_python_bin("aether-stt", request.audio_path, timeout=300)
    output = (result.stdout + "\n" + result.stderr).strip()
    if result.returncode != 0:
        error_detail = output or "stt failed"
        raise HTTPException(status_code=500, detail=error_detail)
    return {"status": "ok", "output": output}


@app.get("/config")
def config() -> dict[str, Any]:
    return load_config().raw


@app.post("/meta/jobs", dependencies=[Depends(require_api_token)])
def meta_job_create(request: MetaJobRequest) -> dict[str, Any]:
    job_id = create_meta_job(
        name=request.name,
        role=request.role,
        prompt=request.prompt,
        image_name=request.image_name,
        notes=request.notes,
    )
    event_data = {"job_id": job_id, "name": request.name, "role": request.role}
    emit_event("meta.job.queued", "aether-api", event_data)
    return {"status": "queued", "job_id": job_id}


@app.get("/meta/jobs")
def meta_job_list(status: str | None = None) -> list[dict[str, Any]]:
    return [dict(row) for row in fetch_meta_jobs(status=status, limit=50)]


@app.get("/meta/jobs/{job_id}")
def meta_job_get(job_id: int) -> dict[str, Any]:
    row = fetch_meta_job(job_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Meta job not found")
    return dict(row)


@app.get("/memory/recent")
def memory_recent(limit: int = 20) -> list[dict[str, Any]]:
    return [dict(row) for row in recent_long_term_memories(limit=limit)]


@app.post("/memory/search", dependencies=[Depends(require_api_token)])
def memory_search(request: MemorySearchRequest) -> list[dict[str, Any]]:
    return [dict(row) for row in search_long_term_memory(request.query, limit=20)]


@app.get("/memory/entities")
def memory_entities(limit: int = 30) -> list[dict[str, Any]]:
    return [dict(row) for row in list_entities(limit=limit)]


@app.get("/memory/graph")
def memory_graph() -> dict[str, Any]:
    return load_memory_graph()


@app.get("/governance/profiles")
def governance_profiles() -> list[dict[str, Any]]:
    return [dict(row) for row in list_governance_profiles()]


@app.post(
    "/governance/profiles",
    dependencies=[Depends(require_api_token)],
)
def governance_profile_update(request: GovernanceProfileRequest) -> dict[str, Any]:
    update_governance_profile(request.source_name, request.capability_profile)
    event_data = {
        "source_name": request.source_name,
        "capability_profile": request.capability_profile,
    }
    emit_event("governance.profile.updated", "aether-api", event_data)
    return {
        "status": "updated",
        "source_name": request.source_name,
        "capability_profile": request.capability_profile,
    }


@app.get("/governance/audit")
def governance_audit(limit: int = 30) -> list[dict[str, Any]]:
    return [dict(row) for row in recent_audit(limit=limit)]


@app.get("/models")
def models_list() -> list[dict[str, Any]]:
    return [dict(row) for row in list_models()]


@app.get("/models/{model_name}")
def model_get(model_name: str) -> dict[str, Any]:
    row = fetch_model(model_name)
    if row is None:
        raise HTTPException(status_code=404, detail="Model not found")
    return dict(row)


@app.post("/models/pull", dependencies=[Depends(require_api_token)])
def models_pull(request: ModelPullRequest) -> dict[str, Any]:
    result = run_python_bin("aether-models", "--pull", request.model_name, timeout=7200)
    output = (result.stdout + "\n" + result.stderr).strip()
    if result.returncode != 0:
        error_detail = output or "model pull failed"
        raise HTTPException(status_code=500, detail=error_detail)
    return {"status": "ok", "model_name": request.model_name, "output": output}


@app.get("/verify")
def verify() -> dict[str, Any]:
    result = run_python_bin("aether-verify", "--json", timeout=180)
    output = (result.stdout + "\n" + result.stderr).strip()
    if result.returncode != 0:
        error_detail = output or "verification failed"
        raise HTTPException(status_code=500, detail=error_detail)
    return cast(dict[str, Any], json.loads(output))


@app.post("/reports/export", dependencies=[Depends(require_api_token)])
def reports_export() -> dict[str, Any]:
    result = run_python_bin("aether-report", timeout=300)
    output = (result.stdout + "\n" + result.stderr).strip()
    if result.returncode != 0:
        error_detail = output or "report export failed"
        raise HTTPException(status_code=500, detail=error_detail)
    return {"status": "ok", "path": output}


@app.get("/release/manifest")
def release_manifest() -> dict[str, Any]:
    manifest_path = AETHER_ROOT / "RELEASE_MANIFEST.json"
    if not manifest_path.exists():
        raise HTTPException(status_code=404, detail="release manifest not found")
    return cast(dict[str, Any], json.loads(manifest_path.read_text(encoding="utf-8")))
