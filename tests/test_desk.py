from __future__ import annotations

import importlib
import sys
from pathlib import Path

from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "lib"))

APP_CSP = (
    "sandbox allow-scripts allow-downloads; "
    "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
    "img-src data: blob:; media-src data: blob:; connect-src 'none'; "
    "form-action 'none'; base-uri 'none'; frame-ancestors 'self'"
)


def _reload_desk(monkeypatch, tmp_path: Path):
    monkeypatch.setenv("AETHER_ROOT", str(REPO_ROOT))
    monkeypatch.setenv("AETHER_MODE", "live")
    monkeypatch.setenv("AETHER_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("AETHER_RUNTIME_DIR", str(tmp_path / "runtime"))
    monkeypatch.setenv("AETHER_LOG_DIR", str(tmp_path / "logs"))
    monkeypatch.setenv("AETHER_VECTOR_BACKEND", "sqlite")
    import aether_core
    import aether_desk
    import aether_palette
    import aether_runtime
    import aether_swarm

    core = importlib.reload(aether_core)
    core.init_event_bus()
    core.ensure_memory_graph()
    desk = importlib.reload(aether_desk)
    runtime = importlib.reload(aether_runtime)
    importlib.reload(aether_swarm)
    palette = importlib.reload(aether_palette)
    return desk, runtime, palette, core


def _make_client(monkeypatch, tmp_path: Path) -> tuple[TestClient, object, object]:
    _desk, _runtime, _palette, core = _reload_desk(monkeypatch, tmp_path)
    import aether_api_app

    api_app = importlib.reload(aether_api_app)
    token = api_app.ensure_api_token()
    return TestClient(api_app.app), token, core


def test_desk_snapshot_and_render(monkeypatch, tmp_path: Path) -> None:
    desk, _runtime, _palette, _core = _reload_desk(monkeypatch, tmp_path)
    snapshot = desk.desk_snapshot(
        {
            "agents": [
                {
                    "agent_name": "aether-executor.service",
                    "desired_state": "running",
                    "actual_state": "running",
                }
            ],
            "latest_plan": {"summary": "check disk", "suggested_command": "df -h"},
            "latest_proposal": {"id": 7, "proposed_command": "df -h"},
            "latest_resource_sample": {"cpu_pct": 12.5, "memory_pct": 40.0},
            "recent_system_events": [
                {"source": "orchestrator", "level": "info", "message": "offline_fallback"}
            ],
        },
        {"mode": "live", "healthy": True, "vector_backend": "sqlite"},
        [{"summary": "disk usage check"}],
    )
    assert snapshot["title"] == "Aether Desk"
    assert snapshot["agents"][0]["name"] == "executor"
    rendered = "\n".join(desk.render_desk_lines(snapshot))
    assert "Aether Desk" in rendered
    assert "df -h" in rendered
    assert "disk usage check" in rendered


def test_desk_html_is_present(monkeypatch, tmp_path: Path) -> None:
    desk, _runtime, _palette, _core = _reload_desk(monkeypatch, tmp_path)
    html = desk.load_desk_html()
    assert "AetherOS" in html
    assert "Strg+Shift+P" in html
    assert "/local/desk-session" in html
    assert "/local/palette" in html
    assert "/local/swarm" in html
    assert "job-badge" in html
    assert "Öffnen" in html
    assert "closePalette" in html
    assert "allow-scripts allow-downloads" in html
    assert "allow-same-origin" not in html
    assert 'maxlength="2000"' in html
    assert "document.hidden" in html
    assert "innerHTML" not in html
    assert "https://aistudio.google.com/apikey" in html
    assert "aistudio.google.com/apikey" in html
    assert "Gemini-Schlüssel" in html
    assert "cdn" not in html.lower()


def test_working_bash_probe(monkeypatch, tmp_path: Path) -> None:
    _desk, runtime, _palette, _core = _reload_desk(monkeypatch, tmp_path)
    bash_path = runtime.working_bash()
    if bash_path is None:
        return
    assert Path(bash_path).exists()


def test_local_match_vs_swarm_routing(monkeypatch, tmp_path: Path) -> None:
    _desk, _runtime, palette, _core = _reload_desk(monkeypatch, tmp_path)
    local = palette.resolve_palette_command("aether-verify")
    assert local["action"] == "launch"
    assert local["match_type"] == "local"
    swarm = palette.resolve_palette_command("4x16 Step-Sequencer 909 + 303")
    assert swarm["action"] == "swarm"
    proposal = palette.resolve_palette_command("df -h")
    assert proposal["action"] == "proposal"
    assert proposal["match_type"] == "governance"


def test_end_to_end_swarm_app_and_csp(monkeypatch, tmp_path: Path) -> None:
    client, token, core = _make_client(monkeypatch, tmp_path)
    core.write_agent_state("ollama", "optional", "standby")
    headers = {"Authorization": f"Bearer {token}", "X-Aether-Desk": "1"}
    prompt = "4x16 Step-Sequencer 909 + 303"
    created = client.post("/local/palette", json={"text": prompt}, headers=headers)
    assert created.status_code == 200
    body = created.json()
    assert body["action"] == "swarm"
    assert body["status"] == "completed"
    slug = body["slug"]
    artifact = client.get(f"/desk/apps/{slug}/index.html")
    assert artifact.status_code == 200
    assert artifact.headers["content-security-policy"] == APP_CSP
    assert "Aether 909+303" in artifact.text
    swarm = client.get("/local/swarm")
    assert swarm.status_code == 200
    assert swarm.json()["offline"] is True
    assert "aether setup --install-ollama" in swarm.json()["message"]
    jobs = client.get("/meta/jobs")
    assert jobs.status_code == 200


def test_security_slug_xss_length_and_duplicates(monkeypatch, tmp_path: Path) -> None:
    client, token, _core = _make_client(monkeypatch, tmp_path)
    headers = {"Authorization": f"Bearer {token}", "X-Aether-Desk": "1"}

    traversal = client.get("/desk/apps/../../etc/passwd/index.html")
    assert traversal.status_code in {400, 404}
    encoded = client.get("/desk/apps/%2e%2e%2fetc%2fpasswd/index.html")
    assert encoded.status_code in {400, 404}
    invalid = client.get("/desk/apps/Not_A_Slug/index.html")
    assert invalid.status_code in {400, 404}

    too_long = client.post(
        "/local/palette",
        json={"text": "x" * 2001},
        headers=headers,
    )
    assert too_long.status_code == 400

    xss = "<img src=x onerror=alert(1)>"
    created = client.post("/local/palette", json={"text": xss}, headers=headers)
    assert created.status_code == 200
    slug = created.json()["slug"]
    stored = client.get("/local/swarm").json()["jobs"][0]["prompt"]
    assert stored == xss
    artifact = client.get(f"/desk/apps/{slug}/index.html")
    assert artifact.status_code == 200
    assert "<img src=x onerror=alert(1)>" not in artifact.text
    assert "&lt;img src=x onerror=alert(1)&gt;" in artifact.text
    host = client.get("/")
    assert "innerHTML" not in host.text

    first = client.post(
        "/local/palette",
        json={"text": "gleicher prompt"},
        headers=headers,
    )
    second = client.post(
        "/local/palette",
        json={"text": "gleicher prompt"},
        headers=headers,
    )
    assert first.json()["slug"] != second.json()["slug"]


def test_offline_standby_does_not_hang(monkeypatch, tmp_path: Path) -> None:
    client, token, core = _make_client(monkeypatch, tmp_path)
    core.write_agent_state("ollama", "optional", "standby")
    headers = {"Authorization": f"Bearer {token}", "X-Aether-Desk": "1"}
    preview = client.get("/local/palette/preview", params={"text": "kleines tool"})
    assert preview.status_code == 200
    created = client.post(
        "/local/palette",
        json={"text": "kleines offline tool"},
        headers=headers,
    )
    assert created.status_code == 200
    body = created.json()
    assert body["offline"] is True
    assert body["status"] == "completed"
    assert "warning" not in body["message"].lower()
    html = client.get(body["artifact_url"])
    assert html.status_code == 200
    assert html.headers["content-security-policy"] == APP_CSP
