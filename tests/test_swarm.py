from __future__ import annotations

import importlib
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "lib"))


def _reload_swarm(monkeypatch, tmp_path: Path, mode: str = "live"):
    monkeypatch.setenv("AETHER_ROOT", str(REPO_ROOT))
    monkeypatch.setenv("AETHER_MODE", mode)
    monkeypatch.setenv("AETHER_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("AETHER_RUNTIME_DIR", str(tmp_path / "runtime"))
    monkeypatch.setenv("AETHER_LOG_DIR", str(tmp_path / "logs"))
    monkeypatch.setenv("AETHER_VECTOR_BACKEND", "sqlite")
    import aether_core
    import aether_swarm

    core = importlib.reload(aether_core)
    core.init_event_bus()
    swarm = importlib.reload(aether_swarm)
    return core, swarm


def test_offline_standby_builds_sequencer_artifact(monkeypatch, tmp_path: Path) -> None:
    core, swarm = _reload_swarm(monkeypatch, tmp_path)
    core.write_agent_state("ollama", "optional", "standby")
    result = swarm.run_swarm_job("4x16 909+303 Step-Sequencer")
    assert result["offline"] is True
    assert "Offline-Fallback" in result["message"]
    html = swarm.artifact_html(int(result["job_id"]))
    assert html is not None
    assert "909+303" in html
    assert "Aether 909+303" in html


def test_artifact_missing_for_unknown_job(monkeypatch, tmp_path: Path) -> None:
    _core, swarm = _reload_swarm(monkeypatch, tmp_path)
    assert swarm.artifact_html(9999) is None


def test_live_mode_without_ollama_row_uses_offline_fallback(monkeypatch, tmp_path: Path) -> None:
    _core, swarm = _reload_swarm(monkeypatch, tmp_path)
    status = swarm.swarm_status()
    assert status["offline"] is True
    assert "Offline-Fallback" in status["message"]
    result = swarm.run_swarm_job("kleines offline tool")
    assert result["offline"] is True
    html = swarm.artifact_html(int(result["job_id"]))
    assert html is not None
    assert "Aether Tool" in html


def test_host_gemini_html_is_used_when_key_and_model_succeed(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "test-key-not-real")
    core, swarm = _reload_swarm(monkeypatch, tmp_path, mode="host")
    monkeypatch.setattr(swarm, "internet_available", lambda force=False: True)
    monkeypatch.setattr(
        swarm,
        "gemini_generate_html",
        lambda _prompt: "<!doctype html><html><body><h1>Gemini App</h1></body></html>",
    )
    assert swarm.gemini_enabled() is True
    result = swarm.run_swarm_job("baue einen lokalen mapper")
    html = swarm.artifact_html(int(result["job_id"]))
    assert html is not None
    assert "Gemini App" in html
    assert result["builder"] == "gemini"
    assert "Gemini hat die App gebaut" in result["message"]
    assert core.fetch_meta_job(int(result["job_id"])) is not None


def test_live_mode_uses_gemini_when_key_is_present(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "test-key-not-real")
    _core, swarm = _reload_swarm(monkeypatch, tmp_path)
    monkeypatch.setattr(swarm, "internet_available", lambda force=False: True)
    called = {"value": False}

    def _fake(_prompt: str) -> str:
        called["value"] = True
        return "<!doctype html><html><body><h1>Live Gemini</h1></body></html>"

    swarm.gemini_generate_html = _fake  # type: ignore[method-assign]
    result = swarm.run_swarm_job("kleines live tool")
    html = swarm.artifact_html(int(result["job_id"]))
    assert called["value"] is True
    assert html is not None
    assert "Live Gemini" in html
    assert result["builder"] == "gemini"
    assert "Aether Tool" not in html


def test_live_mode_without_key_keeps_offline_fallback(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    _core, swarm = _reload_swarm(monkeypatch, tmp_path)
    called = {"value": False}

    def _fail(_prompt: str) -> str:
        called["value"] = True
        return "<!doctype html><html><body>nope</body></html>"

    swarm.gemini_generate_html = _fail  # type: ignore[method-assign]
    result = swarm.run_swarm_job("kleines offline tool")
    html = swarm.artifact_html(int(result["job_id"]))
    assert called["value"] is False
    assert html is not None
    assert "Aether Tool" in html
    assert result["builder"] == "fallback"
    assert "Platzhalterseite" in result["message"]
