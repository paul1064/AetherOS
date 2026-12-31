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


def test_operator_deduplicates_agent_rows(monkeypatch, tmp_path: Path) -> None:
    _setup_live_env(monkeypatch, tmp_path)
    op = _load_script_module("aether_operator_mod", REPO_ROOT / "bin" / "aether-operator")

    raw_agents = [
        {"agent_name": "aether-executor.service", "desired_state": "running", "actual_state": "running", "updated_at": "2026-12-21T18:00:00Z"},
        {"agent_name": "executor", "desired_state": "running", "actual_state": "running", "updated_at": "2026-12-21T18:01:00Z"},
        {"agent_name": "aether-orchestrator.service", "desired_state": "running", "actual_state": "running", "updated_at": "2026-12-21T18:00:00Z"},
        {"agent_name": "orchestrator", "desired_state": "running", "actual_state": "running", "updated_at": "2026-12-21T18:01:00Z"},
        {"agent_name": "aether-supervisor.service", "desired_state": "running", "actual_state": "running", "updated_at": "2026-12-21T18:00:00Z"},
        {"agent_name": "supervisor", "desired_state": "running", "actual_state": "running", "updated_at": "2026-12-21T18:01:00Z"},
        {"agent_name": "aether-vector-memory.service", "desired_state": "running", "actual_state": "running", "updated_at": "2026-12-21T18:00:00Z"},
        {"agent_name": "vector-memory", "desired_state": "running", "actual_state": "running", "updated_at": "2026-12-21T18:01:00Z"},
        {"agent_name": "ollama", "desired_state": "optional", "actual_state": "standby", "updated_at": "2026-12-21T18:01:00Z"},
    ]

    deduped = op.deduplicate_agents(raw_agents)
    names = [row["agent_name"] for row in deduped]
    assert names == ["executor", "ollama", "orchestrator", "supervisor", "vector-memory"]

    rendered = "\n".join(op.lines_from_status({"agents": raw_agents}))
    assert "aether-executor.service" not in rendered
    assert rendered.count("  executor:") == 1
    assert rendered.count("  orchestrator:") == 1
    assert rendered.count("  supervisor:") == 1
    assert rendered.count("  vector-memory:") == 1


def test_orchestrator_skips_ollama_when_standby_and_logs_once(monkeypatch, tmp_path: Path) -> None:
    core = _setup_live_env(monkeypatch, tmp_path)
    core.write_agent_state("ollama", "optional", "standby")
    orch = _load_script_module("aether_orchestrator_standby_mod", REPO_ROOT / "bin" / "aether-orchestrator")

    def _fail_if_called(_prompt: str) -> str:
        raise AssertionError("ollama_generate must not be called when ollama is in optional/standby state")

    monkeypatch.setattr(orch, "ollama_generate", _fail_if_called)

    orch.handle_user_prompt({"text": "show disk usage"})
    orch.handle_user_prompt({"text": "check memory"})

    events = [dict(row) for row in core.recent_system_events(20)]
    orch_events = [row for row in events if row["source"] == "orchestrator"]
    assert len(orch_events) == 1
    assert orch_events[0]["level"] == "info"
    assert "offline_fallback" in orch_events[0]["message"]


def test_orchestrator_connection_error_logs_info_once_in_offline_mode(monkeypatch, tmp_path: Path) -> None:
    core = _setup_live_env(monkeypatch, tmp_path)
    orch = _load_script_module("aether_orchestrator_conn_mod", REPO_ROOT / "bin" / "aether-orchestrator")

    def _raise_conn(_prompt: str) -> str:
        raise ConnectionRefusedError("Connection refused")

    monkeypatch.setattr(orch, "ollama_generate", _raise_conn)

    orch.handle_user_prompt({"text": "show disk usage"})
    orch.handle_user_prompt({"text": "check uptime"})

    events = [dict(row) for row in core.recent_system_events(20)]
    orch_events = [row for row in events if row["source"] == "orchestrator"]
    assert len(orch_events) == 1
    assert orch_events[0]["level"] == "info"
    assert "warning" not in [row["level"] for row in orch_events]


def test_meta_agent_reconcile_running_jobs_is_line_bound(monkeypatch, tmp_path: Path) -> None:
    core = _setup_live_env(monkeypatch, tmp_path)
    meta = _load_script_module("meta_agent_reconcile_mod", REPO_ROOT / "agents" / "meta" / "meta_agent.py")

    job_up = core.create_meta_job("up-job", "analysis", "stay running", "", "")
    job_exited = core.create_meta_job("exited-job", "analysis", "mark failed", "", "")
    core.update_meta_job(job_up, "running", container_name="aether-subagent-1", output_path=str(tmp_path / "up.json"))
    core.update_meta_job(job_exited, "running", container_name="aether-subagent-2", output_path=str(tmp_path / "missing.json"))

    calls: list[list[str]] = []

    def fake_run(cmd, **_kwargs):  # noqa: ANN001
        calls.append(list(cmd))
        return subprocess.CompletedProcess(
            cmd,
            0,
            stdout=(
                "unrelated-container\tExited (0) 3 minutes ago\n"
                "aether-subagent-1\tUp 4 minutes\n"
                "aether-subagent-2\tExited (1) 10 seconds ago\n"
            ),
            stderr="",
        )

    monkeypatch.setattr(meta, "use_local_runner", lambda: False)
    monkeypatch.setattr(meta.subprocess, "run", fake_run)

    meta.reconcile_running_jobs()

    assert len(calls) == 1
    assert calls[0] == ["podman", "ps", "-a", "--format", "{{.Names}}\t{{.Status}}"]
    assert dict(core.fetch_meta_job(job_up))["status"] == "running"
    assert dict(core.fetch_meta_job(job_exited))["status"] == "failed"
