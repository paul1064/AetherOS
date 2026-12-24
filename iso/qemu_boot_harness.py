#!/usr/bin/env python3
# MIT License
"""Headless QEMU serial boot verification harness (stdlib only)."""

from __future__ import annotations

import argparse
import json
import os
import pty
import re
import select
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


def strip_ansi(text: str) -> str:
    return ANSI_ESCAPE_RE.sub("", text)


def kvm_available() -> bool:
    return os.path.exists("/dev/kvm") and os.access("/dev/kvm", os.R_OK | os.W_OK)


def qemu_accel_args() -> list[str]:
    if kvm_available():
        return ["-accel", "kvm", "-cpu", "host"]
    return ["-accel", "tcg,thread=multi", "-cpu", "qemu64"]


def find_ovmf_files() -> tuple[str, str]:
    candidates = [
        ("/usr/share/OVMF/OVMF_CODE_4M.fd", "/usr/share/OVMF/OVMF_VARS_4M.fd"),
        ("/usr/share/OVMF/OVMF_CODE.fd", "/usr/share/OVMF/OVMF_VARS.fd"),
        ("/usr/share/edk2/ovmf/OVMF_CODE.fd", "/usr/share/edk2/ovmf/OVMF_VARS.fd"),
        ("/usr/share/qemu/OVMF_CODE_4M.fd", "/usr/share/qemu/OVMF_VARS_4M.fd"),
    ]
    for code, vars_file in candidates:
        if os.path.exists(code) and os.path.exists(vars_file):
            return code, vars_file
    raise FileNotFoundError("Could not locate OVMF_CODE / OVMF_VARS firmware images.")


def find_ovmf_secboot_files() -> tuple[str, str]:
    candidates = [
        ("/usr/share/OVMF/OVMF_CODE_4M.ms.fd", "/usr/share/OVMF/OVMF_VARS_4M.ms.fd"),
        ("/usr/share/OVMF/OVMF_CODE_4M.secboot.fd", "/usr/share/OVMF/OVMF_VARS_4M.ms.fd"),
        ("/usr/share/OVMF/OVMF_CODE.secboot.fd", "/usr/share/OVMF/OVMF_VARS.ms.fd"),
        ("/usr/share/qemu/OVMF_CODE_4M.ms.fd", "/usr/share/qemu/OVMF_VARS_4M.ms.fd"),
    ]
    for code, vars_file in candidates:
        if os.path.exists(code) and os.path.exists(vars_file):
            return code, vars_file
    raise FileNotFoundError("Could not locate Microsoft-CA Secure Boot OVMF firmware images.")


def build_qemu_cmd(iso_path: str, mode: str, ovmf_vars_copy: str | None) -> list[str]:
    accel_args = qemu_accel_args()
    print(f"[QEMU] accelerator={' '.join(accel_args)}")
    base = [
        "qemu-system-x86_64",
        *accel_args,
        "-smp",
        "2",
        "-m",
        "3072",
        "-nographic",
        "-no-reboot",
        "-monitor",
        "none",
    ]
    if mode == "uefi-secureboot":
        ovmf_code, _ = find_ovmf_secboot_files()
        assert ovmf_vars_copy is not None
        return [
            *base,
            "-machine",
            "q35,smm=on",
            "-global",
            "driver=cfi.pflash01,property=secure,value=on",
            "-global",
            "ICH9-LPC.disable_s3=1",
            "-drive",
            f"if=pflash,format=raw,unit=0,readonly=on,file={ovmf_code}",
            "-drive",
            f"if=pflash,format=raw,unit=1,file={ovmf_vars_copy}",
            "-device",
            "qemu-xhci,id=xhci",
            "-drive",
            f"if=none,id=usbstick,file={iso_path},format=raw,readonly=on",
            "-device",
            "usb-storage,bus=xhci.0,drive=usbstick,removable=on",
        ]
    if mode == "uefi":
        ovmf_code, _ = find_ovmf_files()
        assert ovmf_vars_copy is not None
        return [
            *base,
            "-machine",
            "q35",
            "-drive",
            f"if=pflash,format=raw,readonly=on,file={ovmf_code}",
            "-drive",
            f"if=pflash,format=raw,file={ovmf_vars_copy}",
            "-device",
            "qemu-xhci,id=xhci",
            "-drive",
            f"if=none,id=usbstick,file={iso_path},format=raw,readonly=on",
            "-device",
            "usb-storage,bus=xhci.0,drive=usbstick,removable=on",
        ]
    if mode == "bios":
        return [
            *base,
            "-machine",
            "pc",
            "-drive",
            f"file={iso_path},format=raw,media=disk,snapshot=on",
        ]
    raise ValueError(f"Unsupported mode: {mode}")


class SerialSession:
    def __init__(self, cmd: list[str], log_path: Path) -> None:
        self.log_path = log_path
        self.log_file = log_path.open("w", encoding="utf-8", errors="replace")
        self.master_fd, slave_fd = pty.openpty()
        self.proc = subprocess.Popen(
            cmd,
            stdin=slave_fd,
            stdout=slave_fd,
            stderr=slave_fd,
            close_fds=True,
        )
        os.close(slave_fd)
        self.buffer = ""

    def read_available(self, timeout: float = 0.5) -> str:
        readable, _, _ = select.select([self.master_fd], [], [], timeout)
        if not readable:
            return ""
        try:
            data = os.read(self.master_fd, 4096)
        except OSError:
            return ""
        if not data:
            return ""
        text = data.decode("utf-8", errors="replace")
        self.log_file.write(text)
        self.log_file.flush()
        self.buffer += text
        return text

    def wait_for(self, pattern: str, timeout: float) -> bool:
        deadline = time.time() + timeout
        while time.time() < deadline:
            if pattern in strip_ansi(self.buffer):
                return True
            if self.proc.poll() is not None:
                self.read_available(timeout=0.1)
                if pattern in strip_ansi(self.buffer):
                    return True
                tail = strip_ansi(self.buffer).strip()[-400:]
                raise RuntimeError(f"QEMU exited early (rc={self.proc.returncode}): {tail}")
            self.read_available(timeout=0.5)
        return False

    def send_line(self, line: str) -> None:
        os.write(self.master_fd, (line + "\n").encode("utf-8"))

    def run_cmd(self, command: str, timeout: float = 60.0) -> tuple[int, str]:
        marker = f"__AETHER_DONE_{int(time.time() * 1000)}__"
        self.buffer = ""
        self.send_line(f"{command}; echo {marker}:$?")
        deadline = time.time() + timeout
        regex = re.compile(rf"{re.escape(marker)}:(\d+)")
        while time.time() < deadline:
            clean = strip_ansi(self.buffer)
            match = regex.search(clean)
            if match:
                rc = int(match.group(1))
                output = clean[: match.start()].strip()
                return rc, output
            if self.proc.poll() is not None:
                break
            self.read_available(timeout=0.5)
        raise TimeoutError(f"Command timed out after {timeout}s: {command}")

    def close(self) -> None:
        try:
            if self.proc.poll() is None:
                self.proc.terminate()
                try:
                    self.proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    self.proc.kill()
                    self.proc.wait(timeout=5)
        finally:
            try:
                os.close(self.master_fd)
            except OSError:
                pass
            self.log_file.close()


def verify_mode(iso_path: str, mode: str, log_dir: Path, boot_timeout: int) -> dict[str, Any]:
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / f"qemu-{mode}-serial.log"
    temp_dir = tempfile.mkdtemp(prefix=f"aether-ovmf-{mode}-")
    ovmf_vars_copy: str | None = None
    result: dict[str, Any] = {
        "mode": mode,
        "status": "FAIL",
        "serial_log": str(log_path),
        "checks": {},
        "started_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    }
    session: SerialSession | None = None
    try:
        if mode == "uefi-secureboot":
            _, vars_src = find_ovmf_secboot_files()
            ovmf_vars_copy = os.path.join(temp_dir, "OVMF_VARS.fd")
            shutil.copyfile(vars_src, ovmf_vars_copy)
        elif mode == "uefi":
            _, vars_src = find_ovmf_files()
            ovmf_vars_copy = os.path.join(temp_dir, "OVMF_VARS.fd")
            shutil.copyfile(vars_src, ovmf_vars_copy)

        cmd = build_qemu_cmd(iso_path, mode, ovmf_vars_copy)
        print(f"[QEMU:{mode}] Launching: {' '.join(cmd)}")
        session = SerialSession(cmd, log_path)

        if not session.wait_for("aetheros-live login:", timeout=float(boot_timeout)):
            raise RuntimeError(f"Timed out waiting for login prompt ({boot_timeout}s)")
        result["checks"]["boot_login_prompt"] = {"ok": True}

        login_timeout = 90.0 if not kvm_available() else 30.0
        session.send_line("aether")
        if not session.wait_for("Password:", timeout=login_timeout):
            raise RuntimeError("Timed out waiting for Password prompt")
        session.send_line("aether")
        if not session.wait_for("$", timeout=login_timeout):
            raise RuntimeError("Timed out waiting for shell prompt after login")
        result["checks"]["login"] = {"ok": True}

        # Give aether-api / aether-live-ready time to bind under QEMU TCG + SMM overhead
        api_wait_secs = 180 if not kvm_available() else 90
        session.run_cmd(
            (
                f"for i in $(seq 1 {api_wait_secs}); do "
                "curl -sf --max-time 2 http://127.0.0.1:8011/healthz >/dev/null && break; "
                "sleep 1; done; "
                "curl -sf --max-time 2 http://127.0.0.1:8011/healthz >/dev/null"
            ),
            timeout=float(api_wait_secs + 60),
        )

        checks = [
            ("version", "aether version", lambda rc, out: rc == 0 and "AetherOS" in out),
            (
                "verify_strict",
                "aether verify --strict",
                lambda rc, out: rc == 0 and "Core healthy: yes" in out,
            ),
            (
                "api_healthz",
                "curl -sf http://127.0.0.1:8011/healthz",
                lambda rc, out: rc == 0 and '"status":"ok"' in out.replace(" ", ""),
            ),
            (
                "api_manifest",
                "curl -sf http://127.0.0.1:8011/release/manifest",
                lambda rc, out: rc == 0 and '"name":"AetherOS"' in out.replace(" ", ""),
            ),
            (
                "api_dashboard",
                "curl -sf http://127.0.0.1:8011/",
                lambda rc, out: rc == 0 and "Strg+Shift+P" in out,
            ),
            (
                "tweaks_status",
                "aether tweaks --status",
                lambda rc, out: rc == 0 and "Mode: live" in out and "vm.swappiness = 10" in out,
            ),
        ]
        if mode == "uefi-secureboot":
            checks.insert(
                0,
                (
                    "secure_boot_enabled",
                    "mokutil --sb-state",
                    lambda rc, out: rc == 0 and "SecureBoot enabled" in out,
                ),
            )
        for name, cmd_str, predicate in checks:
            rc, out = session.run_cmd(cmd_str, timeout=60.0)
            ok = predicate(rc, out)
            result["checks"][name] = {"ok": ok, "rc": rc, "output": out[-500:]}
            if not ok:
                raise RuntimeError(f"Check '{name}' failed (rc={rc}): {out[-300:]}")

        # End-to-end pipeline: offline planner -> approve -> executor -> audit
        rc, out = session.run_cmd('aether-shell "show disk usage"', timeout=30.0)
        if rc != 0:
            raise RuntimeError(f"aether-shell submit failed: {out}")
        time.sleep(5)
        rc, plan_out = session.run_cmd("aether-shell --show-last-plan", timeout=30.0)
        plan_ok = rc == 0 and "df -h" in plan_out
        result["checks"]["pipeline_plan"] = {"ok": plan_ok, "rc": rc, "output": plan_out[-500:]}
        if not plan_ok:
            raise RuntimeError(f"Expected offline fallback plan 'df -h', got: {plan_out[-300:]}")

        rc, appr_out = session.run_cmd("aether-shell --approve --note qemu-verify", timeout=30.0)
        if rc != 0:
            raise RuntimeError(f"aether-shell --approve failed: {appr_out}")
        time.sleep(5)
        rc, prop_out = session.run_cmd("aether-shell --show-proposal", timeout=30.0)
        exec_ok = rc == 0 and "Executed: 1" in prop_out and "exit_code=0" in prop_out
        result["checks"]["pipeline_execute"] = {"ok": exec_ok, "rc": rc, "output": prop_out[-500:]}
        if not exec_ok:
            raise RuntimeError(
                f"Expected executed proposal with exit_code=0, got: {prop_out[-300:]}"
            )

        rc, audit_out = session.run_cmd("aether governance --audit", timeout=30.0)
        audit_ok = rc == 0 and "df -h" in audit_out and "success" in audit_out
        result["checks"]["pipeline_audit"] = {"ok": audit_ok, "rc": rc, "output": audit_out[-500:]}
        if not audit_ok:
            raise RuntimeError(f"Expected audit entry for df -h, got: {audit_out[-300:]}")

        rc, profile_out = session.run_cmd(
            "python3 -c \"import json; print(json.load(open('/etc/aetheros/build-manifest.json'))['profile'])\"",
            timeout=30.0,
        )
        profile_name = profile_out.strip().splitlines()[-1].strip() if profile_out.strip() else ""
        result["checks"]["iso_profile"] = {"ok": rc == 0 and bool(profile_name), "rc": rc, "output": profile_out[-200:]}
        if rc != 0 or not profile_name:
            raise RuntimeError(f"Could not read live ISO profile: {profile_out[-300:]}")

        if profile_name == "desktop":
            desktop_checks = [
                (
                    "desktop_sway",
                    "command -v sway && command -v aether-session && command -v aether-web-desk",
                    lambda check_rc, out: check_rc == 0,
                ),
                (
                    "desktop_chromium",
                    "command -v chromium && chromium --version",
                    lambda check_rc, out: check_rc == 0 and "Chromium" in out,
                ),
                (
                    "desktop_login_program",
                    "grep -F aether-live-login /etc/profile.d/zz-aetheros-live-session.sh",
                    lambda check_rc, out: check_rc == 0 and "aether-live-login" in out,
                ),
            ]
            for name, cmd_str, predicate in desktop_checks:
                check_rc, out = session.run_cmd(cmd_str, timeout=60.0)
                ok = predicate(check_rc, out)
                result["checks"][name] = {"ok": ok, "rc": check_rc, "output": out[-500:]}
                if not ok:
                    raise RuntimeError(f"Check '{name}' failed (rc={check_rc}): {out[-300:]}")

        session.send_line("sudo poweroff")
        try:
            session.proc.wait(timeout=30)
        except subprocess.TimeoutExpired:
            pass

        result["status"] = "PASS"
        print(f"[QEMU:{mode}] PASS — all checks succeeded.")
    except Exception as exc:
        result["error"] = str(exc)
        print(f"[QEMU:{mode}] FAIL — {exc}", file=sys.stderr)
    finally:
        result["finished_at"] = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        if session is not None:
            session.close()
        shutil.rmtree(temp_dir, ignore_errors=True)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify AetherOS Live ISO boot in QEMU")
    parser.add_argument("iso_path", help="Path to ISO image")
    parser.add_argument(
        "--mode",
        choices=("uefi-secureboot", "uefi", "bios", "both", "all"),
        default="both",
    )
    parser.add_argument("--report", default="", help="Output JSON report path")
    parser.add_argument("--log-dir", default="", help="Directory for serial logs")
    parser.add_argument(
        "--timeout",
        type=int,
        default=0,
        help="Boot login prompt timeout (seconds). Default: 360 with KVM, 900 with TCG.",
    )
    args = parser.parse_args()

    iso_path = os.path.abspath(args.iso_path)
    if not os.path.exists(iso_path):
        print(f"[ERROR] ISO not found: {iso_path}", file=sys.stderr)
        return 1

    boot_timeout = args.timeout if args.timeout > 0 else (360 if kvm_available() else 900)

    iso_dir = Path(iso_path).parent
    report_path = Path(args.report) if args.report else (iso_dir / "qemu-verification-report.json")
    log_dir = Path(args.log_dir) if args.log_dir else iso_dir

    if args.mode == "both":
        modes = ["uefi-secureboot", "bios"]
    elif args.mode == "all":
        modes = ["uefi-secureboot", "uefi", "bios"]
    else:
        modes = [args.mode]
    results = {mode: verify_mode(iso_path, mode, log_dir, boot_timeout) for mode in modes}

    overall_pass = all(entry["status"] == "PASS" for entry in results.values())
    report = {
        "iso_path": iso_path,
        "overall": "PASS" if overall_pass else "FAIL",
        "results": results,
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"[QEMU] Report written to {report_path} (overall={report['overall']})")
    return 0 if overall_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
