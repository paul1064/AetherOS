#!/usr/bin/env python3
# MIT License
"""Aether Desk: shared view-model, TUI renderer, and local web UI."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from aether_core import AETHER_ROOT

DESK_TITLE = "Aether Desk"


def _text(value: Any, fallback: str = "—") -> str:
    if value is None:
        return fallback
    text = str(value).strip()
    return text if text else fallback


def normalize_agent_name(name: str) -> str:
    normalized = str(name).strip()
    if normalized.endswith(".service"):
        normalized = normalized[: -len(".service")]
    if normalized.startswith("aether-"):
        normalized = normalized[len("aether-") :]
    return normalized


def desk_agents(status: dict[str, Any]) -> list[dict[str, str]]:
    merged: dict[str, dict[str, str]] = {}
    for agent in status.get("agents") or []:
        raw_name = str(agent.get("agent_name", "")).strip()
        if not raw_name:
            continue
        canonical = normalize_agent_name(raw_name)
        merged[canonical] = {
            "name": canonical,
            "desired": _text(agent.get("desired_state")),
            "actual": _text(agent.get("actual_state")),
        }
    return [merged[key] for key in sorted(merged)]


def desk_snapshot(
    status: dict[str, Any] | None = None,
    verify: dict[str, Any] | None = None,
    memories: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    status = status or {}
    verify = verify or {}
    proposal = status.get("latest_proposal") or {}
    plan = status.get("latest_plan") or {}
    resource = status.get("latest_resource_sample") or {}
    events = status.get("recent_system_events") or []
    memory_rows = memories or []
    return {
        "title": DESK_TITLE,
        "mode": _text(verify.get("mode"), "unknown"),
        "healthy": bool(verify.get("healthy")) if verify else False,
        "vector_backend": _text(verify.get("vector_backend"), "unknown"),
        "agents": desk_agents(status),
        "intent": _text(plan.get("summary") or plan.get("intent"), "No intent yet"),
        "command": _text(plan.get("suggested_command"), "none"),
        "proposal_id": proposal.get("id"),
        "proposal_command": _text(proposal.get("proposed_command"), "none"),
        "proposal_approved": proposal.get("approved"),
        "proposal_executed": proposal.get("executed"),
        "cpu": resource.get("cpu_pct"),
        "memory": resource.get("memory_pct"),
        "events": [
            f"{_text(row.get('source'))} {_text(row.get('level'))} {_text(row.get('message'))}"
            for row in events[:5]
        ],
        "memories": [
            _text(row.get("summary") or row.get("content") or row.get("title"))
            for row in memory_rows[:5]
        ],
        "error": status.get("error"),
    }


def render_desk_lines(snapshot: dict[str, Any], width: int = 78) -> list[str]:
    width = max(width, 40)
    rule = "-" * min(width, 78)
    healthy = "yes" if snapshot["healthy"] else "no"
    lines = [
        f"{snapshot['title']}   mode={snapshot['mode']}   healthy={healthy}",
        rule,
        "INTENT",
        f"  {snapshot['intent']}",
        f"  command: {snapshot['command']}",
        "PROPOSAL",
        f"  id={_text(snapshot.get('proposal_id'))}  {snapshot['proposal_command']}",
        "AGENTS",
    ]
    if snapshot.get("error"):
        lines.insert(2, f"  API: {snapshot['error']}")
    if snapshot["agents"]:
        for agent in snapshot["agents"]:
            lines.append(f"  {agent['name']}: {agent['actual']} (want {agent['desired']})")
    else:
        lines.append("  none")
    cpu = snapshot.get("cpu")
    mem = snapshot.get("memory")
    lines.append("RESOURCES")
    if cpu is None and mem is None:
        lines.append("  none")
    else:
        cpu_text = cpu if cpu is not None else "—"
        mem_text = mem if mem is not None else "—"
        lines.append(f"  cpu={cpu_text}  mem={mem_text}")
    lines.append("MEMORY")
    if snapshot["memories"]:
        lines.extend(f"  {item}" for item in snapshot["memories"])
    else:
        lines.append("  none")
    lines.append("EVENTS")
    if snapshot["events"]:
        lines.extend(f"  {item}" for item in snapshot["events"])
    else:
        lines.append("  none")
    lines.append(rule)
    lines.append("p prompt   a approve   x reject   r refresh   q quit")
    return lines


def desk_html_path() -> Path:
    return AETHER_ROOT / "desktop" / "desk" / "index.html"


def load_desk_html() -> str:
    path = desk_html_path()
    if path.exists():
        return path.read_text(encoding="utf-8")
    return (
        "<!doctype html><html><head><title>Aether Desk</title></head>"
        "<body><h1>Aether Desk</h1><p>What should this machine do?</p></body></html>"
    )
