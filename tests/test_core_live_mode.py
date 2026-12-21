from __future__ import annotations

import importlib
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "lib"))


def _reload_core(monkeypatch, tmp_path: Path, extra_env: dict[str, str] | None = None):
    data_dir = tmp_path / "data"
    runtime_dir = tmp_path / "runtime"
    log_dir = tmp_path / "logs"
    monkeypatch.setenv("AETHER_ROOT", str(REPO_ROOT))
    monkeypatch.setenv("AETHER_MODE", "live")
    monkeypatch.setenv("AETHER_DATA_DIR", str(data_dir))
    monkeypatch.setenv("AETHER_RUNTIME_DIR", str(runtime_dir))
    monkeypatch.setenv("AETHER_LOG_DIR", str(log_dir))
    monkeypatch.setenv("AETHER_VECTOR_BACKEND", "sqlite")
    if extra_env:
        for k, v in extra_env.items():
            monkeypatch.setenv(k, v)
    import aether_core

    return importlib.reload(aether_core), data_dir, runtime_dir, log_dir


def test_live_mode_path_separation(monkeypatch, tmp_path: Path) -> None:
    core, data_dir, runtime_dir, log_dir = _reload_core(monkeypatch, tmp_path)
    cfg = core.load_config()

    assert core.is_live_mode() is True
    assert core.vector_backend_name() == "sqlite"
    assert cfg.sqlite_path == (data_dir / "sqlite" / "aether.db").resolve()
    assert Path(cfg.raw["runtime"]["state_dir"]) == (runtime_dir / "state").resolve()
    assert core.get_log_dir() == log_dir.resolve()
    assert core.get_reports_dir() == (data_dir / "reports").resolve()


def test_bootstrap_schema_governance_and_vector_fallback(monkeypatch, tmp_path: Path) -> None:
    core, data_dir, _runtime_dir, _log_dir = _reload_core(monkeypatch, tmp_path)
    core.init_event_bus()
    graph_path = core.ensure_memory_graph()

    assert (data_dir / "sqlite" / "aether.db").exists()
    assert graph_path.exists()
    assert core.load_memory_graph() == {"nodes": [], "edges": []}

    profiles = {row["source_name"]: row["capability_profile"] for row in core.list_governance_profiles()}
    assert profiles["orchestrator"] == "observer"
    assert profiles["selfheal"] == "remediation"

    allowed, _reason = core.command_allowed_for_source("orchestrator", "df -h")
    assert allowed is True
    blocked, _reason = core.command_allowed_for_source("orchestrator", "rm -rf /")
    assert blocked is False
    blocked_unknown, _reason = core.command_allowed_for_source("orchestrator", "curl https://example.com")
    assert blocked_unknown is False

    core.index_memory_document("doc-1", "disk usage check df", {"category": "ops"})
    core.index_memory_document("doc-2", "uptime load average check", {"category": "ops"})
    hits = core.search_vector_memory("disk usage check df", limit=2)
    assert len(hits) == 2
    assert hits[0]["doc_id"] == "doc-1"
    assert hits[0]["score"] >= hits[1]["score"]

    ts_id = core.timestamp_id("evt")
    assert ts_id.startswith("evt-")
