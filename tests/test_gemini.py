from __future__ import annotations

import importlib
import json
import os
import stat
import subprocess
import sys
from email.message import Message
from io import BytesIO
from pathlib import Path
from urllib.error import HTTPError

from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "lib"))

FAKE_KEY = "test-key-not-real"
GEMINI_HTML = "<!doctype html><html><body><h1>Gemini Mock App</h1></body></html>"


def _reload(monkeypatch, tmp_path: Path, mode: str = "live"):
    monkeypatch.setenv("AETHER_ROOT", str(REPO_ROOT))
    monkeypatch.setenv("AETHER_MODE", mode)
    monkeypatch.setenv("AETHER_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("AETHER_RUNTIME_DIR", str(tmp_path / "runtime"))
    monkeypatch.setenv("AETHER_LOG_DIR", str(tmp_path / "logs"))
    monkeypatch.setenv("AETHER_VECTOR_BACKEND", "sqlite")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    import aether_core
    import aether_swarm

    core = importlib.reload(aether_core)
    core.init_event_bus()
    core.ensure_memory_graph()
    swarm = importlib.reload(aether_swarm)
    return core, swarm


def _client(monkeypatch, tmp_path: Path):
    _core, swarm = _reload(monkeypatch, tmp_path)
    import aether_api_app

    api_app = importlib.reload(aether_api_app)
    token = api_app.ensure_api_token()
    headers = {
        "Authorization": f"Bearer {token}",
        "X-Aether-Desk": "1",
        "Origin": "http://127.0.0.1:8011",
    }
    return TestClient(api_app.app), headers, swarm


class _FakeResponse:
    def __init__(self, payload: dict):
        self._payload = json.dumps(payload).encode("utf-8")

    def read(self) -> bytes:
        return self._payload

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False


def test_default_model_and_env_override(monkeypatch, tmp_path: Path) -> None:
    _core, swarm = _reload(monkeypatch, tmp_path)
    assert swarm.DEFAULT_GEMINI_MODEL == "gemini-3.5-flash-lite"
    assert swarm.gemini_model_name() == "gemini-3.5-flash-lite"
    monkeypatch.setenv("GEMINI_MODEL", "custom-gemini-model")
    assert swarm.gemini_model_name() == "custom-gemini-model"


def test_session_key_permissions_and_not_returned(monkeypatch, tmp_path: Path) -> None:
    client, headers, swarm = _client(monkeypatch, tmp_path)
    monkeypatch.setattr(swarm, "internet_available", lambda force=False: True)
    monkeypatch.setattr(swarm, "verify_gemini_key", lambda _key: None)
    status = client.get("/local/gemini")
    assert status.status_code == 200
    assert status.json()["state"] == "no_key"
    assert FAKE_KEY not in status.text

    saved = client.post(
        "/local/gemini/key",
        json={"key": FAKE_KEY, "persist": False},
        headers=headers,
    )
    assert saved.status_code == 200
    body = saved.json()
    assert body["state"] == "key_set"
    assert body["storage"] == "session"
    assert FAKE_KEY not in saved.text
    assert "key" not in body

    session_path = swarm.gemini_session_key_path()
    persist_path = swarm.gemini_persistent_key_path()
    assert session_path.is_file()
    assert not persist_path.exists()
    mode = stat.S_IMODE(session_path.stat().st_mode)
    assert mode == 0o600

    swarm_payload = client.get("/local/swarm")
    assert FAKE_KEY not in swarm_payload.text
    gemini_payload = client.get("/local/gemini")
    assert FAKE_KEY not in gemini_payload.text
    assert gemini_payload.json()["state"] == "key_set"


def test_persist_requires_explicit_choice_and_live_persistence(monkeypatch, tmp_path: Path) -> None:
    client, headers, swarm = _client(monkeypatch, tmp_path)
    monkeypatch.setattr(swarm, "internet_available", lambda force=False: True)
    monkeypatch.setattr(swarm, "verify_gemini_key", lambda _key: None)
    monkeypatch.setattr(swarm, "live_persistence_available", lambda: False)
    denied = client.post(
        "/local/gemini/key",
        json={"key": FAKE_KEY, "persist": True},
        headers=headers,
    )
    assert denied.status_code == 400
    assert "USB-Persistenz" in denied.json()["detail"]
    assert not swarm.gemini_persistent_key_path().exists()

    monkeypatch.setattr(swarm, "live_persistence_available", lambda: True)
    saved = client.post(
        "/local/gemini/key",
        json={"key": FAKE_KEY, "persist": True},
        headers=headers,
    )
    assert saved.status_code == 200
    persist_path = swarm.gemini_persistent_key_path()
    assert persist_path.is_file()
    assert stat.S_IMODE(persist_path.stat().st_mode) == 0o600
    assert FAKE_KEY not in saved.text


def test_cross_site_key_write_is_rejected(monkeypatch, tmp_path: Path) -> None:
    client, headers, swarm = _client(monkeypatch, tmp_path)
    monkeypatch.setattr(swarm, "internet_available", lambda force=False: True)
    monkeypatch.setattr(swarm, "verify_gemini_key", lambda _key: None)
    foreign = dict(headers)
    foreign["Origin"] = "https://evil.example"
    blocked = client.post(
        "/local/gemini/key",
        json={"key": FAKE_KEY, "persist": False},
        headers=foreign,
    )
    assert blocked.status_code == 403
    missing = client.post(
        "/local/gemini/key",
        json={"key": FAKE_KEY, "persist": False},
        headers={"Authorization": headers["Authorization"], "Origin": "http://127.0.0.1:8011"},
    )
    assert missing.status_code == 403
    assert swarm.gemini_api_key() == ""


def test_invalid_key_quota_offline_and_unusable_output(monkeypatch, tmp_path: Path) -> None:
    _core, swarm = _reload(monkeypatch, tmp_path)
    monkeypatch.setattr(swarm, "internet_available", lambda force=False: True)
    swarm._write_key_file(swarm.gemini_session_key_path(), FAKE_KEY)

    def _http_error(code: int, payload: bytes) -> HTTPError:
        return HTTPError(
            "https://generativelanguage.googleapis.com/v1beta/models/x",
            code,
            "error",
            hdrs=Message(),
            fp=BytesIO(payload),
        )

    def _raise_invalid(*_args, **_kwargs):
        raise _http_error(400, b'{"error":{"message":"API_KEY_INVALID"}}')

    monkeypatch.setattr(swarm.urllib.request, "urlopen", _raise_invalid)
    try:
        swarm.gemini_generate_html("baue etwas")
        raise AssertionError("expected invalid key")
    except swarm.GeminiError as exc:
        assert exc.code == "key_rejected"
        assert "abgelehnt" in exc.message

    def _raise_quota(*_args, **_kwargs):
        raise _http_error(429, b'{"error":{"status":"RESOURCE_EXHAUSTED"}}')

    monkeypatch.setattr(swarm.urllib.request, "urlopen", _raise_quota)
    swarm._set_gemini_state("key_set")
    try:
        swarm.gemini_generate_html("baue etwas")
        raise AssertionError("expected quota")
    except swarm.GeminiError as exc:
        assert exc.code == "quota"
        assert "Kontingent" in exc.message

    monkeypatch.setattr(swarm, "internet_available", lambda force=False: False)
    try:
        swarm.gemini_generate_html("baue etwas")
        raise AssertionError("expected offline")
    except swarm.GeminiError as exc:
        assert exc.code == "no_internet"
        assert "Internet" in exc.message

    monkeypatch.setattr(swarm, "internet_available", lambda force=False: True)

    def _unusable(*_args, **_kwargs):
        return _FakeResponse({"candidates": [{"content": {"parts": [{"text": "kein html"}]}}]})

    monkeypatch.setattr(swarm.urllib.request, "urlopen", _unusable)
    try:
        swarm.gemini_generate_html("baue etwas")
        raise AssertionError("expected unusable")
    except swarm.GeminiError as exc:
        assert exc.code == "unusable"
        assert "kein Ersatz" in exc.message or "brauchbare" in exc.message


def test_mocked_gemini_success_builds_real_html(monkeypatch, tmp_path: Path) -> None:
    _core, swarm = _reload(monkeypatch, tmp_path)
    monkeypatch.setattr(swarm, "internet_available", lambda force=False: True)
    swarm._write_key_file(swarm.gemini_session_key_path(), FAKE_KEY)

    def _ok(*_args, **_kwargs):
        return _FakeResponse({"candidates": [{"content": {"parts": [{"text": GEMINI_HTML}]}}]})

    monkeypatch.setattr(swarm.urllib.request, "urlopen", _ok)
    result = swarm.run_swarm_job("baue einen farbmischer")
    html = swarm.artifact_html(int(result["job_id"]))
    assert result["status"] == "completed"
    assert result["builder"] == "gemini"
    assert html is not None
    assert "Gemini Mock App" in html
    assert "Aether Tool" not in html
    assert FAKE_KEY not in json.dumps(result)
    job = _core.fetch_meta_job(int(result["job_id"]))
    assert job is not None
    assert FAKE_KEY not in str(job["notes"])


def test_gemini_failure_does_not_open_placeholder(monkeypatch, tmp_path: Path) -> None:
    _core, swarm = _reload(monkeypatch, tmp_path)
    monkeypatch.setattr(swarm, "internet_available", lambda force=False: True)
    swarm._write_key_file(swarm.gemini_session_key_path(), FAKE_KEY)

    def _boom(_prompt: str) -> str:
        raise swarm.GeminiError("key_rejected", swarm.GEMINI_MESSAGES["key_rejected"])

    monkeypatch.setattr(swarm, "gemini_generate_html", _boom)
    result = swarm.run_swarm_job("baue einen farbmischer")
    assert result["status"] == "failed"
    assert result["open"] is False
    assert "abgelehnt" in result["message"]
    assert swarm.artifact_html(int(result["job_id"])) is None
    job = _core.fetch_meta_job(int(result["job_id"]))
    assert job is not None
    assert FAKE_KEY not in str(job["notes"])
    assert "Aether Tool" not in str(job["notes"])


def test_offline_save_keeps_key_and_reports_no_internet(monkeypatch, tmp_path: Path) -> None:
    client, headers, swarm = _client(monkeypatch, tmp_path)
    monkeypatch.setattr(swarm, "internet_available", lambda force=False: False)
    saved = client.post(
        "/local/gemini/key",
        json={"key": FAKE_KEY, "persist": False},
        headers=headers,
    )
    assert saved.status_code == 200
    assert saved.json()["state"] == "no_internet"
    assert swarm.gemini_session_key_path().is_file()
    assert FAKE_KEY not in saved.text


def test_report_and_clear_do_not_expose_key(monkeypatch, tmp_path: Path) -> None:
    client, headers, swarm = _client(monkeypatch, tmp_path)
    monkeypatch.setattr(swarm, "internet_available", lambda force=False: True)
    monkeypatch.setattr(swarm, "verify_gemini_key", lambda _key: None)
    saved = client.post(
        "/local/gemini/key",
        json={"key": FAKE_KEY, "persist": False},
        headers=headers,
    )
    assert saved.status_code == 200
    report_script = REPO_ROOT / "bin" / "aether-report"
    env = os.environ.copy()
    env["AETHER_ROOT"] = str(REPO_ROOT)
    env["AETHER_MODE"] = "live"
    env["AETHER_DATA_DIR"] = str(tmp_path / "data")
    env["AETHER_RUNTIME_DIR"] = str(tmp_path / "runtime")
    env["AETHER_LOG_DIR"] = str(tmp_path / "logs")
    proc = subprocess.run(
        [sys.executable, str(report_script)],
        text=True,
        capture_output=True,
        env=env,
        timeout=30,
    )
    assert proc.returncode == 0, proc.stderr
    report_path = Path(proc.stdout.strip().splitlines()[-1])
    report_text = report_path.read_text(encoding="utf-8")
    assert FAKE_KEY not in report_text
    cleared = client.delete("/local/gemini/key", headers=headers)
    assert cleared.status_code == 200
    assert cleared.json()["state"] == "no_key"
    assert not swarm.gemini_session_key_path().exists()
    assert FAKE_KEY not in cleared.text
