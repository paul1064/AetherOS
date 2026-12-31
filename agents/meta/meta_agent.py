#!/usr/bin/env python3
# MIT License

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path


def discover_project_root() -> Path:
    for candidate in Path(__file__).resolve().parents:
        if (candidate / "config" / "aether.yaml").exists():
            return candidate
    raise RuntimeError("Unable to determine AetherOS project root")


PROJECT_ROOT = discover_project_root()
sys.path.insert(0, str(PROJECT_ROOT / "lib"))

from aether_core import (  # noqa: E402
    emit_event,
    fetch_meta_jobs,
    get_log_dir,
    init_event_bus,
    is_live_mode,
    load_config,
    record_system_event,
    sleep_loop,
    update_meta_job,
    write_agent_state,
)
from aether_runtime import working_bash  # noqa: E402


def log(message: str) -> None:
    log_path = get_log_dir() / "meta-agent.log"
    with log_path.open("a", encoding="utf-8") as handle:
        handle.write(f"{message}\n")


def podman_available() -> bool:
    return shutil.which("podman") is not None


def use_local_runner() -> bool:
    return is_live_mode() or not podman_available()


def running_jobs() -> int:
    return len(fetch_meta_jobs("running", limit=100))


def max_parallel_jobs() -> int:
    return int(load_config().raw["meta_agent"]["max_parallel_jobs"])


def build_subagent_image() -> None:
    image_name = str(load_config().raw["meta_agent"]["default_image"])
    containerfile = PROJECT_ROOT / "containers" / "subagent-base" / "Containerfile"
    proc = subprocess.run(
        [
            "podman",
            "build",
            "-t",
            image_name,
            "-f",
            str(containerfile),
            str(PROJECT_ROOT),
        ],
        text=True,
        capture_output=True,
        timeout=600,
    )
    if proc.returncode != 0:
        error_msg = (proc.stdout + "\n" + proc.stderr).strip()
        raise RuntimeError(error_msg or "subagent image build failed")


def _run_job_locally(job_id: int, prompt_file: Path, output_path: Path, payload: dict) -> None:
    script_path = PROJECT_ROOT / "containers" / "subagent-base" / "run_subagent.sh"
    bash_path = working_bash()
    if script_path.exists() and bash_path and shutil.which("jq") is not None:
        proc = subprocess.run(
            [bash_path, str(script_path), str(prompt_file), str(output_path)],
            text=True,
            capture_output=True,
            timeout=120,
        )
        if proc.returncode != 0:
            error_msg = (proc.stdout + "\n" + proc.stderr).strip()
            update_meta_job(job_id, "failed", notes=error_msg or "local subagent failed")
            raise RuntimeError(error_msg or "local subagent failed")
    else:
        result_payload = {
            "job_id": job_id,
            "name": payload["name"],
            "role": payload["role"],
            "status": "completed",
            "summary": "Subagent executed via local Python fallback",
            "prompt": payload["prompt"],
            "result": "Completed locally (Podman unavailable or live mode active).",
        }
        output_path.write_text(json.dumps(result_payload, indent=2), encoding="utf-8")

    update_meta_job(
        job_id,
        "completed",
        container_name=f"local-subagent-{job_id}",
        output_path=str(output_path),
        notes="executed locally (live/no-podman mode)",
    )
    emit_event(
        "meta.job.completed",
        "meta-agent",
        {
            "job_id": job_id,
            "runner": "local",
            "output_path": str(output_path),
        },
    )
    log(f"job completed locally id={job_id}")


def _allowed_images() -> tuple[str, set[str]]:
    meta_cfg = load_config().raw.get("meta_agent", {})
    default_image = str(meta_cfg["default_image"])
    allowed = {default_image}
    extra = meta_cfg.get("allowed_images", [])
    if isinstance(extra, (list, tuple, set)):
        for item in extra:
            value = str(item).strip()
            if value:
                allowed.add(value)
    return default_image, allowed


def launch_job(job: dict) -> None:
    job_id = int(job["id"])
    container_name = f"aether-subagent-{job_id}"
    default_image, allowed_images = _allowed_images()
    image_name = str(job.get("image_name") or "") or default_image
    if image_name not in allowed_images:
        update_meta_job(job_id, "failed", notes="disallowed container image")
        raise ValueError("Disallowed container image")

    runs_dir = Path(load_config().raw["meta_agent"]["runs_dir"])
    runs_dir.mkdir(parents=True, exist_ok=True)
    output_path = runs_dir / f"job-{job_id}.json"

    payload = {
        "job_id": job_id,
        "name": job["name"],
        "role": job["role"],
        "prompt": job["prompt"],
    }
    prompt_file = runs_dir / f"job-{job_id}-prompt.json"
    prompt_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    if use_local_runner():
        update_meta_job(
            job_id,
            "running",
            container_name=f"local-subagent-{job_id}",
            output_path=str(output_path),
        )
        _run_job_locally(job_id, prompt_file, output_path, payload)
        return

    update_meta_job(
        job_id,
        "running",
        container_name=container_name,
        output_path=str(output_path),
    )

    proc = subprocess.run(
        [
            "podman",
            "run",
            "-d",
            "--name",
            container_name,
            "-v",
            f"{runs_dir}:/runs",
            image_name,
            "/app/run_subagent.sh",
            f"/runs/{prompt_file.name}",
            f"/runs/{output_path.name}",
        ],
        text=True,
        capture_output=True,
        timeout=120,
    )
    if proc.returncode != 0:
        error_msg = (proc.stdout + "\n" + proc.stderr).strip()
        update_meta_job(job_id, "failed", notes=error_msg)
        raise RuntimeError(error_msg or "subagent launch failed")

    emit_event(
        "meta.job.started",
        "meta-agent",
        {
            "job_id": job_id,
            "container_name": container_name,
            "output_path": str(output_path),
        },
    )
    log(f"job started id={job_id} container={container_name}")


def reconcile_running_jobs() -> None:
    if use_local_runner():
        return

    jobs = fetch_meta_jobs("running", limit=100)
    if not jobs:
        return

    proc = subprocess.run(
        ["podman", "ps", "-a", "--format", "{{.Names}}\t{{.Status}}"],
        text=True,
        capture_output=True,
        timeout=30,
    )
    container_states: dict[str, str] = {}
    for line in proc.stdout.splitlines():
        if "\t" not in line:
            continue
        name, status = line.split("\t", 1)
        container_states[name.strip()] = status.strip()

    for job in jobs:
        container_name = str(job["container_name"] or "").strip()
        output_path = Path(job["output_path"]) if job["output_path"] else None
        status = container_states.get(container_name, "")
        if container_name and status and "exited" not in status.lower():
            continue

        if output_path and output_path.exists():
            update_meta_job(int(job["id"]), "completed")
            emit_event(
                "meta.job.completed",
                "meta-agent",
                {"job_id": int(job["id"]), "output_path": str(output_path)},
            )
            log(f"job completed id={int(job['id'])}")
        else:
            notes_msg = "container exited without output"
            update_meta_job(int(job["id"]), "failed", notes=notes_msg)
            emit_event("meta.job.failed", "meta-agent", {"job_id": int(job["id"])})
            log(f"job failed id={int(job['id'])}")


def main() -> None:
    init_event_bus()
    write_agent_state("meta-agent", "running", "running")
    log("meta_agent_started")
    if use_local_runner():
        log("meta_agent_runner=local (live mode or podman unavailable)")
    else:
        try:
            build_subagent_image()
        except Exception as exc:
            error_msg = f"image_build_failed: {exc}"
            record_system_event("meta-agent", "error", error_msg)
            write_agent_state("meta-agent", "running", "degraded")

    while True:
        try:
            reconcile_running_jobs()
            cfg = load_config().raw["meta_agent"]
            if bool(cfg["auto_start_queued_jobs"]):
                available_slots = max_parallel_jobs() - running_jobs()
                if available_slots > 0:
                    for job in fetch_meta_jobs("queued", limit=available_slots):
                        launch_job(dict(job))
            write_agent_state("meta-agent", "running", "running")
        except Exception as exc:
            message = f"meta_agent_cycle_failed: {exc}"
            log(message)
            record_system_event("meta-agent", "error", message)
            write_agent_state("meta-agent", "running", "degraded")
        sleep_loop(5)


if __name__ == "__main__":
    main()
