# MIT License
# AetherOS Windows Live Companion & Pre-Installer GUI (Chris-Titus-style zero-dep WPF)
# Runs natively on Windows 10/11 while Windows is still running.

[CmdletBinding()]
param(
    [switch]$SelfTest
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
. (Join-Path $ScriptDir "aetheros-win-installer-core.ps1")

if ($SelfTest) {
    $plan = Get-AetherShrinkPlan -CurrentSizeBytes (256GB) -MinSupportedBytes (120GB) -FreeSpaceBytes (110GB) -RequestedAetherGB 64
    if (-not $plan.CanShrink) { throw "SelfTest failed: expected CanShrink=true" }
    Write-Output "AetherOS Windows Installer SelfTest OK"
    exit 0
}

Add-Type -AssemblyName PresentationFramework
Add-Type -AssemblyName PresentationCore
Add-Type -AssemblyName WindowsBase
Add-Type -AssemblyName System.Windows.Forms

[xml]$Xaml = @"
<Window xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation"
        xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml"
        Title="AetherOS Windows Installer &amp; Dual-Boot Studio"
        Height="740" Width="960" MinHeight="640" MinWidth="840"
        WindowStartupLocation="CenterScreen"
        Background="#0F172A" Foreground="#E2E8F0" FontFamily="Segoe UI">
  <Window.Resources>
    <Style TargetType="Button">
      <Setter Property="Background" Value="#1E293B"/>
      <Setter Property="Foreground" Value="#F8FAFC"/>
      <Setter Property="BorderBrush" Value="#38BDF8"/>
      <Setter Property="BorderThickness" Value="1"/>
      <Setter Property="Padding" Value="12,6"/>
      <Setter Property="Margin" Value="4"/>
      <Setter Property="Cursor" Value="Hand"/>
    </Style>
    <Style TargetType="CheckBox">
      <Setter Property="Foreground" Value="#E2E8F0"/>
      <Setter Property="Margin" Value="4,6"/>
      <Setter Property="FontSize" Value="13"/>
    </Style>
    <Style TargetType="TextBox">
      <Setter Property="Background" Value="#1E293B"/>
      <Setter Property="Foreground" Value="#F8FAFC"/>
      <Setter Property="BorderBrush" Value="#334155"/>
      <Setter Property="Padding" Value="6,4"/>
    </Style>
  </Window.Resources>

  <Grid Margin="14">
    <Grid.RowDefinitions>
      <RowDefinition Height="Auto"/>
      <RowDefinition Height="*"/>
      <RowDefinition Height="170"/>
    </Grid.RowDefinitions>

    <!-- Header -->
    <DockPanel Grid.Row="0" Margin="0,0,0,10">
      <StackPanel DockPanel.Dock="Left">
        <TextBlock Text="AetherOS Windows Companion Installer" FontSize="22" FontWeight="Bold" Foreground="#38BDF8"/>
        <TextBlock Text="Backup, Dual-Boot Partitionierung &amp; Vorauswahl bequem unter Windows – ohne Shell-Befehle auswendig lernen." FontSize="12" Foreground="#94A3B8"/>
      </StackPanel>
      <StackPanel DockPanel.Dock="Right" Orientation="Horizontal" VerticalAlignment="Center">
        <CheckBox x:Name="ChkDryRun" Content="Dry-Run (Sicherer Vorschau-Modus)" IsChecked="True" VerticalAlignment="Center" Margin="0,0,12,0" Foreground="#FBBF24" FontWeight="SemiBold"/>
        <Button x:Name="BtnElevate" Content="Als Admin neu starten"/>
      </StackPanel>
    </DockPanel>

    <!-- Main Tabs -->
    <TabControl Grid.Row="1" Background="#1E293B" BorderBrush="#334155">

      <!-- TAB 1: BACKUP -->
      <TabItem Header="  1. Backup (Sicherung)  ">
        <StackPanel Margin="14">
          <TextBlock Text="Schritt 1: Wichtige Windows-Ordner vor der Partitionierung sichern (Robocopy)" FontSize="15" FontWeight="SemiBold" Foreground="#F8FAFC" Margin="0,0,0,8"/>
          <WrapPanel Margin="0,4,0,10">
            <CheckBox x:Name="ChkBackupDesktop" Content="Desktop" IsChecked="True" Width="150"/>
            <CheckBox x:Name="ChkBackupDocuments" Content="Dokumente" IsChecked="True" Width="150"/>
            <CheckBox x:Name="ChkBackupPictures" Content="Bilder" IsChecked="False" Width="150"/>
            <CheckBox x:Name="ChkBackupDownloads" Content="Downloads" IsChecked="False" Width="150"/>
          </WrapPanel>
          <DockPanel Margin="0,4">
            <TextBlock Text="Zusätzlicher Ordner:" Width="140" VerticalAlignment="Center"/>
            <Button x:Name="BtnBrowseExtraSrc" Content="Auswählen..." DockPanel.Dock="Right"/>
            <TextBox x:Name="TxtExtraSrc"/>
          </DockPanel>
          <DockPanel Margin="0,8">
            <TextBlock Text="Backup-Zielordner:" Width="140" VerticalAlignment="Center"/>
            <Button x:Name="BtnBrowseBackupDest" Content="Ziel wählen..." DockPanel.Dock="Right"/>
            <TextBox x:Name="TxtBackupDest" Text="D:\AetherOS-Backup"/>
          </DockPanel>
          <StackPanel Orientation="Horizontal" Margin="0,12,0,0">
            <Button x:Name="BtnRunBackup" Content="Backup starten" Background="#0284C7" FontWeight="Bold"/>
          </StackPanel>
        </StackPanel>
      </TabItem>

      <!-- TAB 2: PARTITION -->
      <TabItem Header="  2. Partition aufteilen (Dual-Boot)  ">
        <Grid Margin="14">
          <Grid.RowDefinitions>
            <RowDefinition Height="Auto"/>
            <RowDefinition Height="*"/>
            <RowDefinition Height="Auto"/>
            <RowDefinition Height="Auto"/>
          </Grid.RowDefinitions>
          <DockPanel Grid.Row="0" Margin="0,0,0,8">
            <TextBlock Text="Schritt 2: Windows-Partition sicher verkleinern, um unzugeordneten Platz für AetherOS zu schaffen" FontSize="14" FontWeight="SemiBold" VerticalAlignment="Center"/>
            <Button x:Name="BtnRefreshDisks" Content="Laufwerke aktualisieren" DockPanel.Dock="Right"/>
          </DockPanel>

          <DataGrid x:Name="GridPartitions" Grid.Row="1" AutoGenerateColumns="True" IsReadOnly="True"
                    Background="#0F172A" Foreground="#0F172A" RowBackground="#E2E8F0" AlternatingRowBackground="#CBD5E1"
                    SelectionMode="Single" Margin="0,4,0,10"/>

          <StackPanel Grid.Row="2" Orientation="Horizontal" VerticalAlignment="Center" Margin="0,4">
            <TextBlock Text="Platz für AetherOS (GB):" VerticalAlignment="Center" Margin="0,0,8,0"/>
            <TextBox x:Name="TxtShrinkGB" Text="64" Width="70" VerticalContentAlignment="Center"/>
            <Button x:Name="BtnPreset32" Content="32 GB"/>
            <Button x:Name="BtnPreset64" Content="64 GB"/>
            <Button x:Name="BtnPreset128" Content="128 GB"/>
            <Button x:Name="BtnCheckShrink" Content="Plan prüfen" Margin="16,4,4,4"/>
            <Button x:Name="BtnExecuteShrink" Content="Partition jetzt verkleinern" Background="#B45309" FontWeight="Bold"/>
          </StackPanel>

          <TextBlock x:Name="LblShrinkPlan" Grid.Row="3" Text="Tipp: Wähle eine Partition (z.B. C:) und klicke auf 'Plan prüfen'. Mindestens 20 GB bleiben immer für Windows reserviert."
                     Foreground="#38BDF8" Margin="0,8,0,0" TextWrapping="Wrap"/>
        </Grid>
      </TabItem>

      <!-- TAB 3: OPTIONS (CHRIS TITUS STYLE) -->
      <TabItem Header="  3. AetherOS Auswahl (Presets)  ">
        <StackPanel Margin="14">
          <TextBlock Text="Schritt 3: Wähle deine AetherOS-Module per Klick (erzeugt aetheros-preseed.env + .json)" FontSize="15" FontWeight="SemiBold" Margin="0,0,0,8"/>
          <StackPanel Orientation="Horizontal" Margin="0,0,0,12">
            <TextBlock Text="Schnell-Presets:" VerticalAlignment="Center" Margin="0,0,8,0" Foreground="#94A3B8"/>
            <Button x:Name="BtnPresetRecommended" Content="Empfohlen (Desktop + DE + Ollama)"/>
            <Button x:Name="BtnPresetMinimal" Content="Minimal (TUI / Leichtgewicht)"/>
            <Button x:Name="BtnPresetDev" Content="Dev-Workstation (Desktop + Podman + qwen3-coder)"/>
          </StackPanel>

          <Grid>
            <Grid.ColumnDefinitions>
              <ColumnDefinition Width="*"/>
              <ColumnDefinition Width="*"/>
            </Grid.ColumnDefinitions>

            <GroupBox Grid.Column="0" Header="Desktop &amp; Eingabe" Foreground="#38BDF8" Margin="0,0,8,0" Padding="8">
              <StackPanel>
                <CheckBox x:Name="ChkOptDesktop" Content="Wayland Desktop (Sway + Waybar + Foot + Fuzzel)" IsChecked="True"/>
                <StackPanel Orientation="Horizontal" Margin="4,8,0,0">
                  <TextBlock Text="Tastaturlayout:" Width="120" VerticalAlignment="Center" Foreground="#E2E8F0"/>
                  <ComboBox x:Name="CmbKeymap" Width="160" SelectedIndex="0">
                    <ComboBoxItem Content="de"/>
                    <ComboBoxItem Content="us"/>
                    <ComboBoxItem Content="ch"/>
                    <ComboBoxItem Content="at"/>
                  </ComboBox>
                </StackPanel>
              </StackPanel>
            </GroupBox>

            <GroupBox Grid.Column="1" Header="KI &amp; Container-Stack" Foreground="#38BDF8" Margin="8,0,0,0" Padding="8">
              <StackPanel>
                <CheckBox x:Name="ChkOptOllama" Content="Ollama lokale KI-Runtime installieren" IsChecked="True"/>
                <CheckBox x:Name="ChkOptPodman" Content="Rootless Podman (Subagent-Container)" IsChecked="False"/>
                <CheckBox x:Name="ChkOptChroma" Content="ChromaDB Vektor-Backend (optional)" IsChecked="False"/>
                <StackPanel Orientation="Horizontal" Margin="4,8,0,0">
                  <TextBlock Text="Start-Modell:" Width="120" VerticalAlignment="Center" Foreground="#E2E8F0"/>
                  <ComboBox x:Name="CmbModel" Width="180" SelectedIndex="1">
                    <ComboBoxItem Content="none"/>
                    <ComboBoxItem Content="qwen2.5:3b"/>
                    <ComboBoxItem Content="qwen3-coder"/>
                    <ComboBoxItem Content="llama3.2:3b"/>
                  </ComboBox>
                </StackPanel>
              </StackPanel>
            </GroupBox>
          </Grid>

          <DockPanel Margin="0,14,0,0">
            <TextBlock Text="Speicherort (z.B. USB-Stick):" Width="180" VerticalAlignment="Center"/>
            <Button x:Name="BtnBrowsePreseedDir" Content="Ordner wählen..." DockPanel.Dock="Right"/>
            <TextBox x:Name="TxtPreseedDir"/>
          </DockPanel>

          <StackPanel Orientation="Horizontal" Margin="0,12,0,0">
            <Button x:Name="BtnExportPreseed" Content="Auswahl speichern (aetheros-preseed.env + .json)" Background="#0284C7" FontWeight="Bold"/>
          </StackPanel>
        </StackPanel>
      </TabItem>

      <!-- TAB 4: ISO & REBOOT -->
      <TabItem Header="  4. ISO prüfen &amp; Neustart  ">
        <StackPanel Margin="14">
          <TextBlock Text="Schritt 4: Live-ISO verifizieren und direkt ins UEFI/Boot-Menü neu starten" FontSize="15" FontWeight="SemiBold" Margin="0,0,0,10"/>
          <DockPanel Margin="0,4">
            <TextBlock Text="AetherOS ISO-Datei:" Width="150" VerticalAlignment="Center"/>
            <Button x:Name="BtnBrowseIso" Content="ISO wählen..." DockPanel.Dock="Right"/>
            <TextBox x:Name="TxtIsoPath"/>
          </DockPanel>
          <StackPanel Orientation="Horizontal" Margin="0,10">
            <Button x:Name="BtnVerifyIso" Content="SHA-256 gegen SHA256SUMS prüfen" Background="#0284C7" FontWeight="Bold"/>
            <Button x:Name="BtnRebootUefi" Content="In UEFI / Boot-Menü neu starten" Background="#991B1B" FontWeight="Bold" Margin="16,4,4,4"/>
          </StackPanel>
          <Border Background="#0F172A" BorderBrush="#334155" BorderThickness="1" Padding="10" Margin="0,10,0,0">
            <TextBlock TextWrapping="Wrap" Foreground="#CBD5E1">
              Nach dem Booten vom AetherOS Live-USB-Stick brauchst du keinen einzigen Shell-Befehl auswendig:
              Im AetherOS Live Hub einfach [6] -> [c] ("Apply Windows Installer Preseed") drücken – alle hier gewählten Optionen (DE-Tastatur, Sway Desktop, Ollama, Podman) werden automatisch eingerichtet.
            </TextBlock>
          </Border>
        </StackPanel>
      </TabItem>

    </TabControl>

    <!-- Live Log -->
    <GroupBox Grid.Row="2" Header="Status &amp; Aktivitätsprotokoll" Foreground="#38BDF8" Margin="0,10,0,0">
      <TextBox x:Name="TxtLog" IsReadOnly="True" TextWrapping="Wrap" VerticalScrollBarVisibility="Auto"
               FontFamily="Consolas" FontSize="12" Background="#020617" Foreground="#A7F3D0" BorderThickness="0"/>
    </GroupBox>
  </Grid>
</Window>
"@

$Reader = New-Object System.Xml.XmlNodeReader $Xaml
$Window = [Windows.Markup.XamlReader]::Load($Reader)

function Find-Ctrl([string]$Name) { return $Window.FindName($Name) }

$ChkDryRun          = Find-Ctrl "ChkDryRun"
$BtnElevate         = Find-Ctrl "BtnElevate"
$ChkBackupDesktop   = Find-Ctrl "ChkBackupDesktop"
$ChkBackupDocuments = Find-Ctrl "ChkBackupDocuments"
$ChkBackupPictures  = Find-Ctrl "ChkBackupPictures"
$ChkBackupDownloads = Find-Ctrl "ChkBackupDownloads"
$TxtExtraSrc        = Find-Ctrl "TxtExtraSrc"
$BtnBrowseExtraSrc  = Find-Ctrl "BtnBrowseExtraSrc"
$TxtBackupDest      = Find-Ctrl "TxtBackupDest"
$BtnBrowseBackupDest= Find-Ctrl "BtnBrowseBackupDest"
$BtnRunBackup       = Find-Ctrl "BtnRunBackup"
$GridPartitions     = Find-Ctrl "GridPartitions"
$BtnRefreshDisks    = Find-Ctrl "BtnRefreshDisks"
$TxtShrinkGB        = Find-Ctrl "TxtShrinkGB"
$BtnPreset32        = Find-Ctrl "BtnPreset32"
$BtnPreset64        = Find-Ctrl "BtnPreset64"
$BtnPreset128       = Find-Ctrl "BtnPreset128"
$BtnCheckShrink     = Find-Ctrl "BtnCheckShrink"
$BtnExecuteShrink   = Find-Ctrl "BtnExecuteShrink"
$LblShrinkPlan      = Find-Ctrl "LblShrinkPlan"
$BtnPresetRecommended = Find-Ctrl "BtnPresetRecommended"
$BtnPresetMinimal   = Find-Ctrl "BtnPresetMinimal"
$BtnPresetDev       = Find-Ctrl "BtnPresetDev"
$ChkOptDesktop      = Find-Ctrl "ChkOptDesktop"
$CmbKeymap          = Find-Ctrl "CmbKeymap"
$ChkOptOllama       = Find-Ctrl "ChkOptOllama"
$ChkOptPodman       = Find-Ctrl "ChkOptPodman"
$ChkOptChroma       = Find-Ctrl "ChkOptChroma"
$CmbModel           = Find-Ctrl "CmbModel"
$TxtPreseedDir      = Find-Ctrl "TxtPreseedDir"
$BtnBrowsePreseedDir= Find-Ctrl "BtnBrowsePreseedDir"
$BtnExportPreseed   = Find-Ctrl "BtnExportPreseed"
$TxtIsoPath         = Find-Ctrl "TxtIsoPath"
$BtnBrowseIso       = Find-Ctrl "BtnBrowseIso"
$BtnVerifyIso       = Find-Ctrl "BtnVerifyIso"
$BtnRebootUefi      = Find-Ctrl "BtnRebootUefi"
$TxtLog             = Find-Ctrl "TxtLog"

function Write-UiLog([string]$Msg) {
    $ts = Get-Date -Format "HH:mm:ss"
    $TxtLog.AppendText("[$ts] $Msg`r`n")
    $TxtLog.ScrollToEnd()
}

$isAdmin = Test-AetherIsAdmin
if ($isAdmin) {
    $BtnElevate.Content = "Admin aktiv"
    $BtnElevate.IsEnabled = $false
}
$TxtPreseedDir.Text = Join-Path $env:USERPROFILE "Desktop\AetherOS-Preseed"
Write-UiLog "AetherOS Windows Companion gestartet (Admin=$($isAdmin), Dry-Run=Aktiv)."

function Select-FolderDialog([string]$Description) {
    $dlg = New-Object System.Windows.Forms.FolderBrowserDialog
    $dlg.Description = $Description
    if ($dlg.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) {
        return $dlg.SelectedPath
    }
    return $null
}

$BtnElevate.Add_Click({
    Start-Process powershell.exe -Verb RunAs -ArgumentList "-NoProfile -ExecutionPolicy Bypass -STA -File `"$($MyInvocation.MyCommand.Path)`""
    $Window.Close()
})

$BtnBrowseExtraSrc.Add_Click({
    $p = Select-FolderDialog "Zusätzlichen Backup-Ordner auswählen"
    if ($p) { $TxtExtraSrc.Text = $p }
})
$BtnBrowseBackupDest.Add_Click({
    $p = Select-FolderDialog "Zielordner für Backup auswählen (z.B. externe Festplatte)"
    if ($p) { $TxtBackupDest.Text = $p }
})
$BtnBrowsePreseedDir.Add_Click({
    $p = Select-FolderDialog "Zielordner oder USB-Stick für aetheros-preseed.env auswählen"
    if ($p) { $TxtPreseedDir.Text = $p }
})
$BtnBrowseIso.Add_Click({
    $dlg = New-Object System.Windows.Forms.OpenFileDialog
    $dlg.Filter = "ISO Images (*.iso)|*.iso|All Files (*.*)|*.*"
    if ($dlg.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) {
        $TxtIsoPath.Text = $dlg.FileName
    }
})

# Tab 1: Backup
$BtnRunBackup.Add_Click({
    $sources = @()
    if ($ChkBackupDesktop.IsChecked)   { $sources += [Environment]::GetFolderPath("Desktop") }
    if ($ChkBackupDocuments.IsChecked) { $sources += [Environment]::GetFolderPath("MyDocuments") }
    if ($ChkBackupPictures.IsChecked)  { $sources += [Environment]::GetFolderPath("MyPictures") }
    if ($ChkBackupDownloads.IsChecked) { $sources += (Join-Path $env:USERPROFILE "Downloads") }
    if (-not [string]::IsNullOrWhiteSpace($TxtExtraSrc.Text)) { $sources += $TxtExtraSrc.Text.Trim() }

    if ($sources.Count -eq 0) {
        Write-UiLog "[WARN] Keine Quellordner ausgewählt."
        return
    }
    $destRoot = $TxtBackupDest.Text.Trim()
    if ([string]::IsNullOrWhiteSpace($destRoot)) {
        Write-UiLog "[ERROR] Bitte Backup-Zielordner angeben."
        return
    }

    $dry = [bool]$ChkDryRun.IsChecked
    $jobs = Build-AetherBackupJobs -SourcePaths $sources -DestinationRoot $destRoot -DryRun:$dry
    foreach ($job in $jobs) {
        Write-UiLog "Robocopy (DryRun=$($job.DryRun)): $($job.Source) -> $($job.Destination)"
        if ($dry) {
            Write-UiLog "  [VORSCHAU] robocopy $($job.Arguments -join ' ')"
        } else {
            $proc = Start-Process -FilePath "robocopy.exe" -ArgumentList $job.Arguments -NoNewWindow -Wait -PassThru
            if ($proc.ExitCode -ge 8) {
                Write-UiLog "  [ERROR] Robocopy ExitCode=$($proc.ExitCode)"
            } else {
                Write-UiLog "  [OK] Sicherung abgeschlossen (ExitCode=$($proc.ExitCode))."
            }
        }
    }
})

# Tab 2: Partitions
$script:PartitionCache = @()
$RefreshDisks = {
    $script:PartitionCache = @(Get-AetherPartitionSnapshot)
    $GridPartitions.ItemsSource = $script:PartitionCache
    Write-UiLog "Partitionen geladen: $($script:PartitionCache.Count) gefunden."
}
$BtnRefreshDisks.Add_Click($RefreshDisks)
& $RefreshDisks

$BtnPreset32.Add_Click({ $TxtShrinkGB.Text = "32" })
$BtnPreset64.Add_Click({ $TxtShrinkGB.Text = "64" })
$BtnPreset128.Add_Click({ $TxtShrinkGB.Text = "128" })

$EvaluateSelectedShrink = {
    $sel = $GridPartitions.SelectedItem
    if (-not $sel) {
        $LblShrinkPlan.Text = "Bitte zuerst eine Partition in der Tabelle auswählen (z.B. C:)."
        return $null
    }
    $reqGB = 0
    if (-not [int]::TryParse($TxtShrinkGB.Text, [ref]$reqGB)) {
        $LblShrinkPlan.Text = "Bitte eine gültige Zahl in GB eingeben."
        return $null
    }
    $plan = Get-AetherShrinkPlan -CurrentSizeBytes $sel.SizeBytes -MinSupportedBytes $sel.MinBytes -FreeSpaceBytes $sel.FreeBytes -RequestedAetherGB $reqGB
    $LblShrinkPlan.Text = "$($sel.Drive) ($($plan.CurrentSizeGB) GB -> $($plan.TargetNewSizeGB) GB): $($plan.Reason)"
    Write-UiLog "Shrink-Plan $($sel.Drive): $($plan.Reason)"
    return [pscustomobject]@{ Partition = $sel; Plan = $plan }
}

$BtnCheckShrink.Add_Click({ & $EvaluateSelectedShrink | Out-Null })

$BtnExecuteShrink.Add_Click({
    $res = & $EvaluateSelectedShrink
    if (-not $res -or -not $res.Plan.CanShrink) { return }
    $p = $res.Partition
    $plan = $res.Plan

    if ($ChkDryRun.IsChecked) {
        Write-UiLog "[DRY-RUN] Resize-Partition -DiskNumber $($p.DiskNumber) -PartitionNumber $($p.PartitionNumber) -Size $($plan.NewSizeBytes)"
        return
    }
    if (-not (Test-AetherIsAdmin)) {
        [System.Windows.MessageBox]::Show("Für die Partitionierung bitte zuerst oben rechts auf 'Als Admin neu starten' klicken.", "Admin erforderlich") | Out-Null
        return
    }
    $confirm = [System.Windows.MessageBox]::Show(
        "Partition $($p.Drive) wirklich von $($plan.CurrentSizeGB) GB auf $($plan.TargetNewSizeGB) GB verkleinern?`nEs entstehen $($plan.ReclaimedGB) GB unzugeordneter Speicher für AetherOS.",
        "Partition verkleinern bestätigen",
        [System.Windows.MessageBoxButton]::YesNo,
        [System.Windows.MessageBoxImage]::Warning
    )
    if ($confirm -ne [System.Windows.MessageBoxResult]::Yes) {
        Write-UiLog "Partitionierung abgebrochen."
        return
    }
    try {
        Resize-Partition -DiskNumber $p.DiskNumber -PartitionNumber $p.PartitionNumber -Size $plan.NewSizeBytes
        Write-UiLog "[OK] Partition $($p.Drive) erfolgreich auf $($plan.TargetNewSizeGB) GB verkleinert!"
        & $RefreshDisks
    } catch {
        Write-UiLog "[ERROR] Partitionierung fehlgeschlagen: $($_.Exception.Message)"
    }
})

# Tab 3: Options / Presets
$BtnPresetRecommended.Add_Click({
    $ChkOptDesktop.IsChecked = $true
    $ChkOptOllama.IsChecked = $true
    $ChkOptPodman.IsChecked = $false
    $ChkOptChroma.IsChecked = $false
    $CmbKeymap.SelectedIndex = 0
    $CmbModel.SelectedIndex = 1
    Write-UiLog "Preset 'Empfohlen' gewählt (Desktop + DE + Ollama qwen2.5:3b)."
})
$BtnPresetMinimal.Add_Click({
    $ChkOptDesktop.IsChecked = $false
    $ChkOptOllama.IsChecked = $false
    $ChkOptPodman.IsChecked = $false
    $ChkOptChroma.IsChecked = $false
    $CmbKeymap.SelectedIndex = 0
    $CmbModel.SelectedIndex = 0
    Write-UiLog "Preset 'Minimal' gewählt."
})
$BtnPresetDev.Add_Click({
    $ChkOptDesktop.IsChecked = $true
    $ChkOptOllama.IsChecked = $true
    $ChkOptPodman.IsChecked = $true
    $ChkOptChroma.IsChecked = $true
    $CmbKeymap.SelectedIndex = 0
    $CmbModel.SelectedIndex = 2
    Write-UiLog "Preset 'Dev-Workstation' gewählt (Desktop + Podman + ChromaDB + qwen3-coder)."
})

$BtnExportPreseed.Add_Click({
    $km = ($CmbKeymap.SelectedItem).Content.ToString()
    $md = ($CmbModel.SelectedItem).Content.ToString()
    $reqGB = 64
    [void][int]::TryParse($TxtShrinkGB.Text, [ref]$reqGB)

    $preseed = New-AetherPreseedObject `
        -Keymap $km `
        -InstallDesktop ([bool]$ChkOptDesktop.IsChecked) `
        -InstallPodman ([bool]$ChkOptPodman.IsChecked) `
        -InstallOllama ([bool]$ChkOptOllama.IsChecked) `
        -InstallChromaDB ([bool]$ChkOptChroma.IsChecked) `
        -OllamaModel $md `
        -TargetPartitionGB $reqGB

    $outDir = $TxtPreseedDir.Text.Trim()
    if ([string]::IsNullOrWhiteSpace($outDir)) {
        Write-UiLog "[ERROR] Bitte Zielordner für Preseed angeben."
        return
    }
    $exported = Export-AetherPreseed -Preseed $preseed -OutputDirectory $outDir
    Write-UiLog "[OK] Preseed gespeichert: $($exported.EnvPath) & $($exported.JsonPath)"
})

# Tab 4: ISO & Reboot
$BtnVerifyIso.Add_Click({
    $iso = $TxtIsoPath.Text.Trim()
    if ([string]::IsNullOrWhiteSpace($iso)) {
        Write-UiLog "[WARN] Bitte zuerst eine AetherOS ISO-Datei auswählen."
        return
    }
    Write-UiLog "Prüfe SHA-256 für $iso ..."
    $res = Test-AetherIsoChecksum -IsoPath $iso
    if ($res.Valid) {
        Write-UiLog "[OK] $($res.Message)"
    } else {
        Write-UiLog "[ERROR] $($res.Message)"
    }
})

$BtnRebootUefi.Add_Click({
    if ($ChkDryRun.IsChecked) {
        Write-UiLog "[DRY-RUN] shutdown.exe /r /fw /t 5"
        return
    }
    if (-not (Test-AetherIsAdmin)) {
        [System.Windows.MessageBox]::Show("Für den direkten UEFI-Neustart bitte zuerst als Admin neu starten.", "Admin erforderlich") | Out-Null
        return
    }
    $confirm = [System.Windows.MessageBox]::Show(
        "PC jetzt in 5 Sekunden ins UEFI / Boot-Menü neu starten?",
        "UEFI-Neustart bestätigen",
        [System.Windows.MessageBoxButton]::YesNo,
        [System.Windows.MessageBoxImage]::Warning
    )
    if ($confirm -eq [System.Windows.MessageBoxResult]::Yes) {
        Start-Process "shutdown.exe" -ArgumentList "/r /fw /t 5" -NoNewWindow
    }
})

$Window.ShowDialog() | Out-Null
