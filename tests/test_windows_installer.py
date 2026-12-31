from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
WIN_DIR = REPO_ROOT / "windows"


def _ps_exe() -> str | None:
    if os.name != "nt":
        return None
    return shutil.which("powershell.exe") or shutil.which("pwsh")


def test_windows_installer_files_present() -> None:
    assert (WIN_DIR / "AetherOS-Installer.bat").exists()
    assert (WIN_DIR / "aetheros-win-installer.ps1").exists()
    assert (WIN_DIR / "aetheros-win-installer-core.ps1").exists()


@pytest.mark.skipif(_ps_exe() is None, reason="PowerShell required on Windows")
def test_windows_powershell_syntax_and_core_logic(tmp_path: Path) -> None:
    ps = _ps_exe()
    assert ps is not None
    core_ps1 = str(WIN_DIR / "aetheros-win-installer-core.ps1")
    gui_ps1 = str(WIN_DIR / "aetheros-win-installer.ps1")
    out_dir = str(tmp_path / "preseed_out")

    script = f"""
$ErrorActionPreference = 'Stop'
foreach ($f in @('{core_ps1}', '{gui_ps1}')) {{
    $tokens = $null
    $errors = $null
    [void][System.Management.Automation.Language.Parser]::ParseFile($f, [ref]$tokens, [ref]$errors)
    if ($errors -and $errors.Count -gt 0) {{
        throw "Syntax error in $f : $($errors[0].Message)"
    }}
}}

. '{core_ps1}'

# 1. Valid shrink plan
$ok = Get-AetherShrinkPlan -CurrentSizeBytes (256GB) -MinSupportedBytes (120GB) -FreeSpaceBytes (110GB) -RequestedAetherGB 64
if (-not $ok.CanShrink -or $ok.ReclaimedGB -ne 64) {{ throw 'Expected valid shrink plan' }}

# 2. Reject < 20 GB Windows headroom
$tight = Get-AetherShrinkPlan -CurrentSizeBytes (256GB) -MinSupportedBytes (120GB) -FreeSpaceBytes (70GB) -RequestedAetherGB 64
if ($tight.CanShrink) {{ throw 'Expected shrink rejection when < 20 GB Windows free space remains' }}

# 3. Reject < 16 GB AetherOS size
$small = Get-AetherShrinkPlan -CurrentSizeBytes (256GB) -MinSupportedBytes (120GB) -FreeSpaceBytes (110GB) -RequestedAetherGB 8
if ($small.CanShrink) {{ throw 'Expected shrink rejection for < 16 GB' }}

# 4. Backup DryRun includes /L
$jobs = @(Build-AetherBackupJobs -SourcePaths @('C:\\Users\\Test\\Desktop') -DestinationRoot 'D:\\Backup' -DryRun)
if ($jobs.Count -ne 1 -or ($jobs[0].Arguments -notcontains '/L')) {{ throw 'Expected DryRun /L flag' }}

# 5. Export preseed
$pre = New-AetherPreseedObject -Keymap 'de' -InstallDesktop $true -InstallPodman $true -InstallOllama $true -OllamaModel 'qwen2.5:3b' -TargetPartitionGB 64
$exp = Export-AetherPreseed -Preseed $pre -OutputDirectory '{out_dir}'
if (-not (Test-Path $exp.JsonPath) -or -not (Test-Path $exp.EnvPath)) {{ throw 'Preseed files missing' }}

# 6. Checksum verification
$fakeIso = Join-Path '{out_dir}' 'aetheros-live-test.iso'
Set-Content -LiteralPath $fakeIso -Value 'aetheros-test-payload' -NoNewline
$hash = (Get-FileHash -LiteralPath $fakeIso -Algorithm SHA256).Hash.ToLowerInvariant()
Set-Content -LiteralPath (Join-Path '{out_dir}' 'SHA256SUMS') -Value "$hash  aetheros-live-test.iso"
$chk = Test-AetherIsoChecksum -IsoPath $fakeIso
if (-not $chk.Valid) {{ throw 'Expected valid ISO checksum' }}

# 7. Fail-Closed when SHA256SUMS is missing
$noSumsDir = Join-Path '{out_dir}' 'no_sums'
New-Item -ItemType Directory -Path $noSumsDir -Force | Out-Null
$isoNoSums = Join-Path $noSumsDir 'aetheros-unverified.iso'
Set-Content -LiteralPath $isoNoSums -Value 'aetheros-unverified-payload' -NoNewline
$chkNoSums = Test-AetherIsoChecksum -IsoPath $isoNoSums
if ($chkNoSums.Valid) {{ throw 'Expected Fail-Closed (Valid = $false) when SHA256SUMS is missing' }}
if ([string]::IsNullOrWhiteSpace($chkNoSums.Actual)) {{ throw 'Expected computed SHA-256 hash in Fail-Closed result' }}

Write-Output 'WIN_CORE_OK'
"""
    proc = subprocess.run([ps, "-NoProfile", "-Command", script], text=True, capture_output=True, timeout=30)
    assert proc.returncode == 0, f"PowerShell test failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    assert "WIN_CORE_OK" in proc.stdout

    env_bytes = (tmp_path / "preseed_out" / "aetheros-preseed.env").read_bytes()
    assert b"\r\n" not in env_bytes, "aetheros-preseed.env must use LF line endings for Linux bash"
    env_text = env_bytes.decode("utf-8")
    assert "AETHER_KEYMAP=de" in env_text
    assert "AETHER_INSTALL_DESKTOP=true" in env_text
    assert "AETHER_INSTALL_PODMAN=true" in env_text

    preseed_json = json.loads((tmp_path / "preseed_out" / "aetheros-preseed.json").read_text(encoding="utf-8-sig"))
    assert preseed_json["keymap"] == "de"
    assert preseed_json["profile"] == "desktop"
