# MIT License
# Core testable logic for the AetherOS Windows GUI Installer (PowerShell 5.1+)

Set-StrictMode -Version Latest

function Get-AetherShrinkPlan {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)][int64]$CurrentSizeBytes,
        [Parameter(Mandatory = $true)][int64]$MinSupportedBytes,
        [Parameter(Mandatory = $true)][int64]$FreeSpaceBytes,
        [Parameter(Mandatory = $true)][int]$RequestedAetherGB,
        [int]$MinWindowsFreeGB = 20
    )

    $gb = [int64]1073741824
    $requestedBytes = [int64]$RequestedAetherGB * $gb
    $minFreeBytes = [int64]$MinWindowsFreeGB * $gb

    if ($RequestedAetherGB -lt 16) {
        return [pscustomobject]@{
            CanShrink        = $false
            Reason           = "AetherOS benötigt mindestens 16 GB freien Platz."
            CurrentSizeGB    = [math]::Round($CurrentSizeBytes / $gb, 2)
            TargetNewSizeGB  = [math]::Round($CurrentSizeBytes / $gb, 2)
            NewSizeBytes     = $CurrentSizeBytes
            ReclaimedGB      = 0
            RemainingFreeGB  = [math]::Round($FreeSpaceBytes / $gb, 2)
        }
    }

    $targetNewBytes = $CurrentSizeBytes - $requestedBytes
    $remainingFreeBytes = $FreeSpaceBytes - $requestedBytes
    $maxShrinkByWin = $CurrentSizeBytes - $MinSupportedBytes
    $maxShrinkByFree = $FreeSpaceBytes - $minFreeBytes
    $safeMaxBytes = [math]::Min($maxShrinkByWin, $maxShrinkByFree)

    if ($targetNewBytes -lt $MinSupportedBytes) {
        return [pscustomobject]@{
            CanShrink        = $false
            Reason           = "Nicht genug unfragmentierter Platz laut Windows (max. $([math]::Floor([math]::Max([int64]0, [int64]$maxShrinkByWin) / $gb)) GB verkleinerbar)."
            CurrentSizeGB    = [math]::Round($CurrentSizeBytes / $gb, 2)
            TargetNewSizeGB  = [math]::Round($CurrentSizeBytes / $gb, 2)
            NewSizeBytes     = $CurrentSizeBytes
            ReclaimedGB      = 0
            RemainingFreeGB  = [math]::Round($FreeSpaceBytes / $gb, 2)
        }
    }

    if ($remainingFreeBytes -lt $minFreeBytes) {
        return [pscustomobject]@{
            CanShrink        = $false
            Reason           = "Sicherheitsgrenze: Windows braucht mindestens ${MinWindowsFreeGB} GB freien Restspeicher (max. $([math]::Floor([math]::Max([int64]0, [int64]$safeMaxBytes) / $gb)) GB sicher verfügbar)."
            CurrentSizeGB    = [math]::Round($CurrentSizeBytes / $gb, 2)
            TargetNewSizeGB  = [math]::Round($CurrentSizeBytes / $gb, 2)
            NewSizeBytes     = $CurrentSizeBytes
            ReclaimedGB      = 0
            RemainingFreeGB  = [math]::Round($FreeSpaceBytes / $gb, 2)
        }
    }

    return [pscustomobject]@{
        CanShrink        = $true
        Reason           = "OK: Windows behält $([math]::Round($remainingFreeBytes / $gb, 1)) GB freien Speicher."
        CurrentSizeGB    = [math]::Round($CurrentSizeBytes / $gb, 2)
        TargetNewSizeGB  = [math]::Round($targetNewBytes / $gb, 2)
        NewSizeBytes     = $targetNewBytes
        ReclaimedGB      = $RequestedAetherGB
        RemainingFreeGB  = [math]::Round($remainingFreeBytes / $gb, 2)
    }
}

function Build-AetherBackupJobs {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)][string[]]$SourcePaths,
        [Parameter(Mandatory = $true)][string]$DestinationRoot,
        [switch]$DryRun
    )

    $jobs = @()
    foreach ($src in $SourcePaths) {
        if ([string]::IsNullOrWhiteSpace($src)) { continue }
        $leaf = Split-Path -Path $src -Leaf
        if ([string]::IsNullOrWhiteSpace($leaf)) { $leaf = "RootBackup" }
        $dest = [System.IO.Path]::Combine($DestinationRoot, $leaf)
        $argsList = @($src, $dest, "/E", "/R:1", "/W:1", "/NP", "/NFL", "/NDL")
        if ($DryRun) {
            $argsList += "/L"
        }
        $jobs += [pscustomobject]@{
            Source      = $src
            Destination = $dest
            DryRun      = [bool]$DryRun
            Arguments   = $argsList
        }
    }
    return ,$jobs
}

function New-AetherPreseedObject {
    [CmdletBinding()]
    param(
        [string]$Keymap = "de",
        [bool]$InstallDesktop = $true,
        [bool]$InstallPodman = $false,
        [bool]$InstallOllama = $true,
        [bool]$InstallChromaDB = $false,
        [string]$OllamaModel = "qwen2.5:3b",
        [int]$TargetPartitionGB = 64
    )

    $cleanKeymap = ($Keymap -replace '[^a-zA-Z0-9_-]', '')
    if ([string]::IsNullOrWhiteSpace($cleanKeymap)) { $cleanKeymap = "de" }

    $profile = if ($InstallDesktop) { "desktop" } else { "minimal" }

    return [ordered]@{
        schema_version      = 1
        generated_from      = "windows-gui"
        generated_at_utc    = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
        profile             = $profile
        keymap              = $cleanKeymap
        install_desktop     = $InstallDesktop
        install_podman      = $InstallPodman
        install_ollama      = $InstallOllama
        install_chromadb    = $InstallChromaDB
        ollama_model        = $OllamaModel
        target_partition_gb = $TargetPartitionGB
    }
}

function Export-AetherPreseed {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)][System.Collections.IDictionary]$Preseed,
        [Parameter(Mandatory = $true)][string]$OutputDirectory
    )

    if (-not (Test-Path -LiteralPath $OutputDirectory)) {
        New-Item -ItemType Directory -Path $OutputDirectory -Force | Out-Null
    }

    $jsonPath = Join-Path $OutputDirectory "aetheros-preseed.json"
    $envPath  = Join-Path $OutputDirectory "aetheros-preseed.env"

    $Preseed | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $jsonPath -Encoding UTF8

    $boolStr = {
        param([bool]$v)
        if ($v) { "true" } else { "false" }
    }

    $envLines = @(
        "# Generated by AetherOS Windows Installer GUI",
        "# Apply on AetherOS Live USB via: sudo aether-live-setup --apply-preseed",
        "AETHER_PROFILE=$($Preseed['profile'])",
        "AETHER_KEYMAP=$($Preseed['keymap'])",
        "AETHER_INSTALL_DESKTOP=$(& $boolStr $Preseed['install_desktop'])",
        "AETHER_INSTALL_PODMAN=$(& $boolStr $Preseed['install_podman'])",
        "AETHER_INSTALL_OLLAMA=$(& $boolStr $Preseed['install_ollama'])",
        "AETHER_INSTALL_CHROMADB=$(& $boolStr $Preseed['install_chromadb'])",
        "AETHER_OLLAMA_MODEL=$($Preseed['ollama_model'])",
        "AETHER_TARGET_PARTITION_GB=$($Preseed['target_partition_gb'])"
    )
    # Write LF line endings so Linux bash parses without CRLF issues
    $envText = ($envLines -join "`n") + "`n"
    [System.IO.File]::WriteAllText($envPath, $envText, [System.Text.UTF8Encoding]::new($false))

    return [pscustomobject]@{
        JsonPath = $jsonPath
        EnvPath  = $envPath
    }
}

function Test-AetherIsoChecksum {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)][string]$IsoPath,
        [string]$Sha256SumsPath = ""
    )

    if (-not (Test-Path -LiteralPath $IsoPath)) {
        return [pscustomobject]@{
            Valid    = $false
            Actual   = ""
            Expected = ""
            Message  = "ISO-Datei nicht gefunden: $IsoPath"
        }
    }

    $actual = (Get-FileHash -LiteralPath $IsoPath -Algorithm SHA256).Hash.ToLowerInvariant()
    $isoName = Split-Path -Path $IsoPath -Leaf

    if ([string]::IsNullOrWhiteSpace($Sha256SumsPath)) {
        $candidate = Join-Path (Split-Path -Path $IsoPath -Parent) "SHA256SUMS"
        if (Test-Path -LiteralPath $candidate) {
            $Sha256SumsPath = $candidate
        }
    }

    if ([string]::IsNullOrWhiteSpace($Sha256SumsPath) -or -not (Test-Path -LiteralPath $Sha256SumsPath)) {
        return [pscustomobject]@{
            Valid    = $false
            Actual   = $actual
            Expected = ""
            Message  = "SHA256SUMS-Datei fehlt - Verifikation fehlgeschlagen (Fail-Closed). Berechneter SHA-256: $actual"
        }
    }

    $expected = ""
    foreach ($line in (Get-Content -LiteralPath $Sha256SumsPath)) {
        if ($line -match '^\s*([0-9a-fA-F]{64})\s+\*?(.+?)\s*$') {
            if ($Matches[2] -eq $isoName) {
                $expected = $Matches[1].ToLowerInvariant()
                break
            }
        }
    }

    if ([string]::IsNullOrWhiteSpace($expected)) {
        return [pscustomobject]@{
            Valid    = $false
            Actual   = $actual
            Expected = ""
            Message  = "Eintrag für '$isoName' nicht in SHA256SUMS gefunden."
        }
    }

    $match = ($actual -eq $expected)
    return [pscustomobject]@{
        Valid    = $match
        Actual   = $actual
        Expected = $expected
        Message  = if ($match) { "SHA-256 verifiziert (OK): $actual" } else { "SHA-256 MISMATCH! Erwartet: $expected, Tatsächlich: $actual" }
    }
}

function Test-AetherIsAdmin {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = New-Object Security.Principal.WindowsPrincipal($identity)
    return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Get-AetherPartitionSnapshot {
    $gb = [int64]1073741824
    $rows = @()
    try {
        $parts = Get-Partition | Where-Object { $_.DriveLetter -and $_.Size -gt 0 }
        foreach ($p in $parts) {
            $vol = Get-Volume -DriveLetter $p.DriveLetter -ErrorAction SilentlyContinue
            $minBytes = $p.Size
            try {
                $sup = Get-PartitionSupportedSize -DiskNumber $p.DiskNumber -PartitionNumber $p.PartitionNumber -ErrorAction Stop
                $minBytes = $sup.SizeMin
            } catch {
                # Non-admin or non-NTFS partition
            }
            $freeBytes = if ($vol) { [int64]$vol.SizeRemaining } else { 0 }
            $maxShrinkGB = [math]::Floor([math]::Max([int64]0, [int64]($p.Size - $minBytes)) / $gb)
            $rows += [pscustomobject]@{
                Drive            = "$($p.DriveLetter):"
                DiskNumber       = $p.DiskNumber
                PartitionNumber  = $p.PartitionNumber
                FileSystem       = if ($vol) { $vol.FileSystem } else { "Unknown" }
                SizeGB           = [math]::Round($p.Size / $gb, 1)
                FreeGB           = [math]::Round($freeBytes / $gb, 1)
                MaxShrinkGB      = $maxShrinkGB
                SizeBytes        = [int64]$p.Size
                MinBytes         = [int64]$minBytes
                FreeBytes        = $freeBytes
            }
        }
    } catch {
        # Fallback if Storage module unavailable
    }
    return $rows
}
