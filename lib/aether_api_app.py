#!/usr/bin/env python3
# MIT License

from __future__ import annotations

import hmac
import json
import os
import secrets
import subprocess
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
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse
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


app = FastAPI(title="AetherOS Local Control API", version="0.13.0", lifespan=lifespan)

LIVE_DASHBOARD_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>AetherOS Live Control Dashboard</title>
  <style>
    :root {
      color-scheme: dark;
      --bg: #0b1120;
      --card: #111827;
      --border: #1f2937;
      --text: #e5e7eb;
      --muted: #94a3b8;
      --accent: #38bdf8;
      --ok: #22c55e;
      --warn: #f59e0b;
      --err: #ef4444;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      background: var(--bg);
      color: var(--text);
      padding: 24px;
    }
    header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      border-bottom: 1px solid var(--border);
      padding-bottom: 16px;
      margin-bottom: 20px;
    }
    h1 { margin: 0; font-size: 1.4rem; color: var(--accent); }
    .meta { color: var(--muted); font-size: 0.85rem; }
    .grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(290px, 1fr));
      gap: 16px;
    }
    .card {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 16px;
    }
    .card h2 {
      margin: 0 0 10px 0;
      font-size: 0.95rem;
      color: var(--accent);
      text-transform: uppercase;
      letter-spacing: 0.05em;
    }
    table { width: 100%; border-collapse: collapse; font-size: 0.82rem; }
    th, td { text-align: left; padding: 4px 6px; border-bottom: 1px solid var(--border); }
    .badge { padding: 2px 7px; border-radius: 999px; font-size: 0.72rem; }
    .ok { background: rgba(34,197,94,.18); color: var(--ok); }
    .warn { background: rgba(245,158,11,.18); color: var(--warn); }
    .err { background: rgba(239,68,68,.18); color: var(--err); }
    pre { margin: 0; white-space: pre-wrap; font-size: 0.78rem; color: var(--muted); }
    button {
      background: var(--card);
      border: 1px solid var(--accent);
      color: var(--accent);
      padding: 6px 12px;
      border-radius: 6px;
      cursor: pointer;
      font-family: inherit;
    }
  </style>
</head>
<body>
  <header>
    <div>
      <h1>AetherOS Live Control Dashboard</h1>
      <div class="meta" id="meta">Loading runtime state...</div>
    </div>
    <button onclick="refresh()">Refresh</button>
  </header>
  <main class="grid">
    <section class="card">
      <h2>System Verify</h2>
      <div id="verify">Loading...</div>
    </section>
    <section class="card">
      <h2>Agents</h2>
      <table id="agents"><tr><th>Agent</th><th>Desired</th><th>Actual</th></tr></table>
    </section>
    <section class="card">
      <h2>Models</h2>
      <table id="models"><tr><th>Model</th><th>Role</th><th>Installed</th></tr></table>
    </section>
    <section class="card">
      <h2>Governance Profiles</h2>
      <table id="gov"><tr><th>Source</th><th>Profile</th></tr></table>
    </section>
    <section class="card">
      <h2>Latest Plan &amp; Proposal</h2>
      <pre id="plan">Loading...</pre>
    </section>
    <section class="card">
      <h2>Release Manifest</h2>
      <pre id="manifest">Loading...</pre>
    </section>
  </main>
  <script>
    function badge(val) {
      const v = String(val || "").toLowerCase();
      const cls = ["ok", "active", "running", "present", "true"].includes(v)
        ? "ok"
        : (["standby", "starting", "optional", "absent", "false"].includes(v) ? "warn" : "err");
      return `<span class="badge ${cls}">${v}</span>`;
    }
    async function getJson(url) {
      const res = await fetch(url);
      if (!res.ok) throw new Error(`${url}: HTTP ${res.status}`);
      return res.json();
    }
    async function refresh() {
      try {
        const [status, manifest, models, gov, verify] = await Promise.all([
          getJson("/status"),
          getJson("/release/manifest"),
          getJson("/models"),
          getJson("/governance/profiles"),
          getJson("/verify").catch(() => null),
        ]);
        document.getElementById("manifest").textContent = JSON.stringify(manifest, null, 2);
        const mode = verify ? verify.mode : "unknown";
        const vec = verify ? verify.vector_backend : "unknown";
        document.getElementById("meta").textContent = `mode=${mode} | vector=${vec}`;
        if (verify) {
          document.getElementById("verify").innerHTML =
            `Core healthy: ${badge(verify.healthy)}<br>` +
            `API: ${badge(verify.api.status)}<br>` +
            `Persistence: ${badge(verify.persistence.status)}`;
        } else {
          document.getElementById("verify").textContent = "Verification endpoint unavailable";
        }
        document.getElementById("agents").innerHTML =
          "<tr><th>Agent</th><th>Desired</th><th>Actual</th></tr>" +
          status.agents.map(
            a => `<tr><td>${a.agent_name}</td><td>${a.desired_state}</td>` +
                 `<td>${badge(a.actual_state)}</td></tr>`
          ).join("");
        document.getElementById("models").innerHTML =
          "<tr><th>Model</th><th>Role</th><th>Installed</th></tr>" +
          models.map(
            m => `<tr><td>${m.model_name}</td><td>${m.role}</td>` +
                 `<td>${badge(Boolean(m.installed))}</td></tr>`
          ).join("");
        document.getElementById("gov").innerHTML =
          "<tr><th>Source</th><th>Profile</th></tr>" +
          gov.map(
            g => `<tr><td>${g.source_name}</td><td>${g.capability_profile}</td></tr>`
          ).join("");
        document.getElementById("plan").textContent = JSON.stringify({
          latest_plan: status.latest_plan,
          latest_proposal: status.latest_proposal,
        }, null, 2);
      } catch (err) {
        document.getElementById("meta").textContent = "Error: " + err.message;
      }
    }
    refresh();
    setInterval(refresh, 5000);
  </script>
</body>
</html>
"""


class SubmitPromptRequest(BaseModel):
    text: str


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


@app.get("/", response_class=HTMLResponse)
def dashboard() -> str:
    return LIVE_DASHBOARD_HTML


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
    result = subprocess.run(
        [str(AETHER_ROOT / "bin" / "aether-screenshot")],
        text=True,
        capture_output=True,
        timeout=120,
    )
    output = (result.stdout + "\n" + result.stderr).strip()
    if result.returncode != 0:
        error_detail = output or "screenshot failed"
        raise HTTPException(status_code=500, detail=error_detail)
    return {"status": "ok", "output": output}


@app.post("/multimodal/stt", dependencies=[Depends(require_api_token)])
def multimodal_stt(request: SpeechRequest) -> dict[str, Any]:
    result = subprocess.run(
        [str(AETHER_ROOT / "bin" / "aether-stt"), request.audio_path],
        text=True,
        capture_output=True,
        timeout=300,
    )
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
    result = subprocess.run(
        [str(AETHER_ROOT / "bin" / "aether-models"), "--pull", request.model_name],
        text=True,
        capture_output=True,
        timeout=7200,
    )
    output = (result.stdout + "\n" + result.stderr).strip()
    if result.returncode != 0:
        error_detail = output or "model pull failed"
        raise HTTPException(status_code=500, detail=error_detail)
    return {"status": "ok", "model_name": request.model_name, "output": output}


@app.get("/verify")
def verify() -> dict[str, Any]:
    result = subprocess.run(
        [str(AETHER_ROOT / "bin" / "aether-verify"), "--json"],
        text=True,
        capture_output=True,
        timeout=180,
    )
    output = (result.stdout + "\n" + result.stderr).strip()
    if result.returncode != 0:
        error_detail = output or "verification failed"
        raise HTTPException(status_code=500, detail=error_detail)
    return cast(dict[str, Any], json.loads(output))


@app.post("/reports/export", dependencies=[Depends(require_api_token)])
def reports_export() -> dict[str, Any]:
    result = subprocess.run(
        [str(AETHER_ROOT / "bin" / "aether-report")],
        text=True,
        capture_output=True,
        timeout=300,
    )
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
