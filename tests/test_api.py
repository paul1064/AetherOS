from __future__ import annotations

import importlib
import sys
from pathlib import Path

from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "lib"))


def _make_client(monkeypatch, tmp_path: Path) -> tuple[TestClient, object]:
    monkeypatch.setenv("AETHER_ROOT", str(REPO_ROOT))
    monkeypatch.setenv("AETHER_MODE", "live")
    monkeypatch.setenv("AETHER_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("AETHER_RUNTIME_DIR", str(tmp_path / "runtime"))
    monkeypatch.setenv("AETHER_LOG_DIR", str(tmp_path / "logs"))
    monkeypatch.setenv("AETHER_VECTOR_BACKEND", "sqlite")

    import aether_core

    core = importlib.reload(aether_core)
    core.init_event_bus()
    core.ensure_memory_graph()

    import aether_api_app

    api_app = importlib.reload(aether_api_app)
    token = api_app.ensure_api_token()
    return TestClient(api_app.app), token


def test_api_read_and_auth_endpoints(monkeypatch, tmp_path: Path) -> None:
    client, token = _make_client(monkeypatch, tmp_path)

    resp = client.get("/healthz")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"
    assert resp.json()["mode"] == "live"
    assert resp.json()["vector_backend"] == "sqlite"

    dash = client.get("/")
    assert dash.status_code == 200
    assert "AetherOS" in dash.text
    assert "Strg+Shift+P" in dash.text

    session = client.get("/local/desk-session")
    assert session.status_code == 200
    assert session.json()["token"] == token

    manifest = client.get("/release/manifest")
    assert manifest.status_code == 200
    assert manifest.json()["name"] == "AetherOS"

    verify = client.get("/verify")
    assert verify.status_code == 200
    assert verify.json()["mode"] == "live"
    assert client.get("/status").status_code == 200
    assert client.get("/models").status_code == 200
    assert len(client.get("/governance/profiles").json()) >= 3

    # POST endpoints require bearer token
    unauth = client.post("/shell/submit", json={"text": "show disk usage"})
    assert unauth.status_code == 401

    headers = {"Authorization": f"Bearer {token}"}
    submit = client.post("/shell/submit", json={"text": "show disk usage"}, headers=headers)
    assert submit.status_code == 200
    assert submit.json()["status"] == "queued"

    palette = client.post(
        "/local/palette",
        json={"text": "build a small tuner"},
        headers=headers,
    )
    assert palette.status_code == 200
    body = palette.json()
    assert body["action"] == "swarm"
    assert body["status"] == "completed"
    assert body["open"] is True
    artifact = client.get(body["artifact_url"])
    assert artifact.status_code == 200
    assert "Aether Tool" in artifact.text
    assert "Content-Security-Policy" in artifact.headers
    swarm = client.get("/local/swarm")
    assert swarm.status_code == 200
    assert "jobs" in swarm.json()

    meta = client.post(
        "/meta/jobs",
        json={"name": "test-job", "role": "analysis", "prompt": "check state"},
        headers=headers,
    )
    assert meta.status_code == 200
    job_id = meta.json()["job_id"]
    assert client.get(f"/meta/jobs/{job_id}").status_code == 200


def test_api_security_allowlists_and_desk_session_hardening(monkeypatch, tmp_path: Path) -> None:
    client, token = _make_client(monkeypatch, tmp_path)
    headers = {"Authorization": f"Bearer {token}"}

    # Loopback Host / Origin / Sec-Fetch-Site enforcement on /local/desk-session
    assert (
        client.get("/local/desk-session", headers={"Host": "evil.rebind:8011"}).status_code == 403
    )
    assert (
        client.get("/local/desk-session", headers={"Origin": "http://evil.example"}).status_code
        == 403
    )
    assert (
        client.get("/local/desk-session", headers={"Sec-Fetch-Site": "cross-site"}).status_code
        == 403
    )
    ok_session = client.get(
        "/local/desk-session",
        headers={
            "Host": "127.0.0.1:8011",
            "Origin": "http://127.0.0.1:8011",
            "Sec-Fetch-Site": "same-origin",
        },
    )
    assert ok_session.status_code == 200
    assert ok_session.json()["token"] == token
    assert (
        client.get("/local/desk-session", headers={"Host": "[::1]:8011"}).status_code == 200
    )

    # Disallowed container image on POST /meta/jobs
    bad_meta = client.post(
        "/meta/jobs",
        json={
            "name": "bad-img",
            "role": "analysis",
            "prompt": "check state",
            "image_name": "docker.io/evil/escape:latest",
        },
        headers=headers,
    )
    assert bad_meta.status_code == 400

    # Unknown capability profile on POST /governance/profiles
    bad_profile = client.post(
        "/governance/profiles",
        json={"source_name": "aether-api", "capability_profile": "root-unrestricted"},
        headers=headers,
    )
    assert bad_profile.status_code == 400

    good_profile = client.post(
        "/governance/profiles",
        json={"source_name": "aether-api", "capability_profile": "observer"},
        headers=headers,
    )
    assert good_profile.status_code == 200

    # Outside pytest, testclient/testserver must not be trusted
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    assert client.get("/local/desk-session").status_code == 403
