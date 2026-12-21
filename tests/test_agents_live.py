from __future__ import annotations

import importlib
import importlib.machinery
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "lib"))


def _load_script_module(name: str, path: Path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def _setup_live_env(monkeypatch, tmp_path: Path):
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
    return core


def test_orchestrator_offline_fallback_planner(monkeypatch, tmp_path: Path) -> None:
    _setup_live_env(monkeypatch, tmp_path)
    orch = _load_script_module("aether_orchestrator_mod", REPO_ROOT / "bin" / "aether-orchestrator")

    plan_disk = orch.plan_offline_fallback("show disk usage")
    assert plan_disk["suggested_command"] == "df -h"
    assert plan_disk["intent"] == "offline_fallback"
    assert plan_disk["needs_confirmation"] is True

    plan_mem = orch.plan_offline_fallback("check memory")
    assert plan_mem["suggested_command"] == "free -h"

    plan_unknown = orch.plan_offline_fallback("compose a symphony")
    assert plan_unknown["suggested_command"] == ""


def test_memory_curator_skips_memory_curated_loop(monkeypatch, tmp_path: Path) -> None:
    core = _setup_live_env(monkeypatch, tmp_path)
    curator = _load_script_module("memory_curator_mod", REPO_ROOT / "agents" / "memory" / "memory_curator.py")

    skipped = curator.curate_event(
        {"id": 1, "event_type": "memory.curated", "source": "memory-curator", "payload_json": "{}"}
    )
    assert skipped is False
    assert core.recent_long_term_memories() == []

    curated = curator.curate_event(
        {
            "id": 2,
            "event_type": "user.prompt.received",
            "source": "aether-api",
            "payload_json": json.dumps({"text": "Check System Status"}),
        }
    )
    assert curated is True
    assert len(core.recent_long_term_memories()) == 1


def test_meta_agent_local_execution_fallback(monkeypatch, tmp_path: Path) -> None:
    core = _setup_live_env(monkeypatch, tmp_path)
    meta = _load_script_module("meta_agent_mod", REPO_ROOT / "agents" / "meta" / "meta_agent.py")

    assert meta.use_local_runner() is True
    job_id = core.create_meta_job("test", "analysis", "inspect live state", "", "")
    job = dict(core.fetch_meta_job(job_id))
    meta.launch_job(job)

    updated = dict(core.fetch_meta_job(job_id))
    assert updated["status"] == "completed"
    assert Path(updated["output_path"]).exists()


def test_verify_json_structure(monkeypatch, tmp_path: Path) -> None:
    _setup_live_env(monkeypatch, tmp_path)
    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "bin" / "aether-verify"), "--json"],
        text=True,
        capture_output=True,
        timeout=30,
    )
    assert proc.returncode == 0
    payload = json.loads(proc.stdout)
    assert payload["mode"] == "live"
    assert payload["vector_backend"] == "sqlite"
    assert "units" in payload
    assert "api" in payload
    assert "files" in payload
    assert "optional" in payload
    assert "persistence" in payload
