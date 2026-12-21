from __future__ import annotations

import importlib
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "lib"))


def _reload_swarm(monkeypatch, tmp_path: Path):
    monkeypatch.setenv("AETHER_ROOT", str(REPO_ROOT))
    monkeypatch.setenv("AETHER_MODE", "live")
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
