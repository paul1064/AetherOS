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
$script:ScriptPath = $MyInvocation.MyCommand.Path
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
        Background="#0B1016" Foreground="#E8EFF7" FontFamily="Segoe UI">
  <Window.Resources>
    <SolidColorBrush x:Key="BrushSurface" Color="#0B1016"/>
    <SolidColorBrush x:Key="BrushSunken" Color="#070B10"/>
    <SolidColorBrush x:Key="BrushElevated" Color="#121922"/>
    <SolidColorBrush x:Key="BrushOverlay" Color="#18222E"/>
    <SolidColorBrush x:Key="BrushOnSurface" Color="#E8EFF7"/>
    <SolidColorBrush x:Key="BrushMuted" Color="#96A8BC"/>
    <SolidColorBrush x:Key="BrushBorder" Color="#2B3948"/>
    <SolidColorBrush x:Key="BrushBorderStrong" Color="#647C96"/>
    <SolidColorBrush x:Key="BrushPrimary" Color="#0369A1"/>
    <SolidColorBrush x:Key="BrushPrimaryHover" Color="#075985"/>
    <SolidColorBrush x:Key="BrushPrimarySoft" Color="#102B3D"/>
    <SolidColorBrush x:Key="BrushFocus" Color="#7DD3FC"/>
    <SolidColorBrush x:Key="BrushAccent" Color="#38BDF8"/>
    <SolidColorBrush x:Key="BrushWarning" Color="#FBBF24"/>
    <SolidColorBrush x:Key="BrushWarningBg" Color="#92400E"/>
    <SolidColorBrush x:Key="BrushDanger" Color="#F87171"/>
    <SolidColorBrush x:Key="BrushDangerBg" Color="#B91C1C"/>
    <SolidColorBrush x:Key="BrushSuccess" Color="#4ADE80"/>

    <Style x:Key="AetherFocusVisual">
      <Setter Property="Control.Template">
        <Setter.Value>
          <ControlTemplate>
            <Rectangle Margin="-2" Stroke="{StaticResource BrushFocus}" StrokeThickness="2" RadiusX="3" RadiusY="3"/>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>

    <Style TargetType="Button">
      <Setter Property="Background" Value="{StaticResource BrushOverlay}"/>
      <Setter Property="Foreground" Value="{StaticResource BrushOnSurface}"/>
      <Setter Property="BorderBrush" Value="{StaticResource BrushBorderStrong}"/>
      <Setter Property="BorderThickness" Value="1"/>
      <Setter Property="Padding" Value="12,6"/>
      <Setter Property="Margin" Value="4"/>
      <Setter Property="Cursor" Value="Hand"/>
      <Setter Property="FocusVisualStyle" Value="{StaticResource AetherFocusVisual}"/>
      <Setter Property="Template">
        <Setter.Value>
          <ControlTemplate TargetType="Button">
            <Border x:Name="Bd" Background="{TemplateBinding Background}" BorderBrush="{TemplateBinding BorderBrush}"
                    BorderThickness="{TemplateBinding BorderThickness}" CornerRadius="4" Padding="{TemplateBinding Padding}">
              <ContentPresenter HorizontalAlignment="Center" VerticalAlignment="Center"/>
            </Border>
            <ControlTemplate.Triggers>
              <Trigger Property="IsMouseOver" Value="True">
                <Setter TargetName="Bd" Property="BorderBrush" Value="{StaticResource BrushAccent}"/>
              </Trigger>
              <Trigger Property="IsEnabled" Value="False">
                <Setter Property="Opacity" Value="0.55"/>
              </Trigger>
            </ControlTemplate.Triggers>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>

    <Style x:Key="PrimaryButton" TargetType="Button" BasedOn="{StaticResource {x:Type Button}}">
      <Setter Property="Background" Value="{StaticResource BrushPrimary}"/>
      <Setter Property="Foreground" Value="#FFFFFF"/>
      <Setter Property="BorderBrush" Value="{StaticResource BrushAccent}"/>
      <Setter Property="FontWeight" Value="SemiBold"/>
    </Style>

    <Style x:Key="WarningButton" TargetType="Button" BasedOn="{StaticResource {x:Type Button}}">
      <Setter Property="Background" Value="{StaticResource BrushWarningBg}"/>
      <Setter Property="Foreground" Value="#FFFFFF"/>
      <Setter Property="BorderBrush" Value="{StaticResource BrushWarning}"/>
      <Setter Property="FontWeight" Value="SemiBold"/>
    </Style>

    <Style x:Key="DangerButton" TargetType="Button" BasedOn="{StaticResource {x:Type Button}}">
      <Setter Property="Background" Value="{StaticResource BrushDangerBg}"/>
      <Setter Property="Foreground" Value="#FFFFFF"/>
      <Setter Property="BorderBrush" Value="{StaticResource BrushDanger}"/>
      <Setter Property="FontWeight" Value="SemiBold"/>
    </Style>

    <Style TargetType="CheckBox">
      <Setter Property="Foreground" Value="{StaticResource BrushOnSurface}"/>
      <Setter Property="Margin" Value="4,6"/>
      <Setter Property="FontSize" Value="13"/>
      <Setter Property="FocusVisualStyle" Value="{StaticResource AetherFocusVisual}"/>
    </Style>

    <Style TargetType="TextBox">
      <Setter Property="Background" Value="{StaticResource BrushSunken}"/>
      <Setter Property="Foreground" Value="{StaticResource BrushOnSurface}"/>
      <Setter Property="CaretBrush" Value="{StaticResource BrushOnSurface}"/>
      <Setter Property="BorderBrush" Value="{StaticResource BrushBorderStrong}"/>
      <Setter Property="BorderThickness" Value="1"/>
      <Setter Property="Padding" Value="6,4"/>
      <Setter Property="FocusVisualStyle" Value="{StaticResource AetherFocusVisual}"/>
    </Style>

    <Style TargetType="TabItem">
      <Setter Property="Foreground" Value="{StaticResource BrushMuted}"/>
      <Setter Property="Background" Value="{StaticResource BrushSurface}"/>
      <Setter Property="Padding" Value="12,7"/>
      <Setter Property="FontWeight" Value="SemiBold"/>
      <Setter Property="FocusVisualStyle" Value="{StaticResource AetherFocusVisual}"/>
      <Setter Property="Template">
        <Setter.Value>
          <ControlTemplate TargetType="TabItem">
            <Border x:Name="TabBd" Background="{TemplateBinding Background}"
                    BorderBrush="Transparent" BorderThickness="0,0,0,2" Padding="{TemplateBinding Padding}" Margin="0,0,4,0">
              <ContentPresenter ContentSource="Header" HorizontalAlignment="Center" VerticalAlignment="Center"/>
            </Border>
            <ControlTemplate.Triggers>
              <Trigger Property="IsMouseOver" Value="True">
                <Setter TargetName="TabBd" Property="Background" Value="{StaticResource BrushElevated}"/>
                <Setter Property="Foreground" Value="{StaticResource BrushOnSurface}"/>
              </Trigger>
              <Trigger Property="IsSelected" Value="True">
                <Setter TargetName="TabBd" Property="Background" Value="{StaticResource BrushOverlay}"/>
                <Setter TargetName="TabBd" Property="BorderBrush" Value="{StaticResource BrushAccent}"/>
                <Setter Property="Foreground" Value="{StaticResource BrushOnSurface}"/>
              </Trigger>
            </ControlTemplate.Triggers>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>

    <Style TargetType="ComboBoxItem">
      <Setter Property="Background" Value="{StaticResource BrushElevated}"/>
      <Setter Property="Foreground" Value="{StaticResource BrushOnSurface}"/>
      <Setter Property="Padding" Value="8,5"/>
      <Style.Triggers>
        <Trigger Property="IsHighlighted" Value="True">
          <Setter Property="Background" Value="{StaticResource BrushPrimarySoft}"/>
          <Setter Property="Foreground" Value="{StaticResource BrushOnSurface}"/>
        </Trigger>
        <Trigger Property="IsSelected" Value="True">
          <Setter Property="Background" Value="{StaticResource BrushPrimarySoft}"/>
          <Setter Property="Foreground" Value="{StaticResource BrushOnSurface}"/>
        </Trigger>
      </Style.Triggers>
    </Style>

    <Style TargetType="ComboBox">
      <Setter Property="Background" Value="{StaticResource BrushElevated}"/>
      <Setter Property="Foreground" Value="{StaticResource BrushOnSurface}"/>
      <Setter Property="BorderBrush" Value="{StaticResource BrushBorderStrong}"/>
      <Setter Property="BorderThickness" Value="1"/>
      <Setter Property="Padding" Value="6,4"/>
      <Setter Property="FocusVisualStyle" Value="{StaticResource AetherFocusVisual}"/>
      <Setter Property="Template">
        <Setter.Value>
          <ControlTemplate TargetType="ComboBox">
            <Grid>
              <ToggleButton x:Name="ToggleButton" Focusable="False"
                            IsChecked="{Binding IsDropDownOpen, Mode=TwoWay, RelativeSource={RelativeSource TemplatedParent}}"
                            ClickMode="Press"
                            Background="{StaticResource BrushElevated}"
                            BorderBrush="{StaticResource BrushBorderStrong}" BorderThickness="1">
                <ToggleButton.Template>
                  <ControlTemplate TargetType="ToggleButton">
                    <Border Background="{TemplateBinding Background}" BorderBrush="{TemplateBinding BorderBrush}" BorderThickness="1" CornerRadius="3">
                      <Grid>
                        <Grid.ColumnDefinitions>
                          <ColumnDefinition Width="*"/>
                          <ColumnDefinition Width="22"/>
                        </Grid.ColumnDefinitions>
                        <Path Grid.Column="1" HorizontalAlignment="Center" VerticalAlignment="Center"
                              Fill="{StaticResource BrushMuted}" Data="M 0 0 L 4 4 L 8 0 Z"/>
                      </Grid>
                    </Border>
                  </ControlTemplate>
                </ToggleButton.Template>
              </ToggleButton>
              <ContentPresenter IsHitTestVisible="False" Content="{TemplateBinding SelectionBoxItem}"
                                ContentTemplate="{TemplateBinding SelectionBoxItemTemplate}"
                                Margin="8,4,24,4" VerticalAlignment="Center" HorizontalAlignment="Left"
                                TextElement.Foreground="{StaticResource BrushOnSurface}"/>
              <Popup x:Name="Popup" Placement="Bottom" IsOpen="{TemplateBinding IsDropDownOpen}" AllowsTransparency="True" Focusable="False" PopupAnimation="None">
                <Border Background="{StaticResource BrushElevated}" BorderBrush="{StaticResource BrushBorderStrong}" BorderThickness="1"
                        MinWidth="{TemplateBinding ActualWidth}">
                  <ScrollViewer MaxHeight="200">
                    <StackPanel IsItemsHost="True" KeyboardNavigation.DirectionalNavigation="Contained"/>
                  </ScrollViewer>
                </Border>
              </Popup>
            </Grid>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>

    <Style x:Key="AetherColumnHeader" TargetType="DataGridColumnHeader">
      <Setter Property="Background" Value="{StaticResource BrushSurface}"/>
      <Setter Property="Foreground" Value="{StaticResource BrushMuted}"/>
      <Setter Property="BorderBrush" Value="{StaticResource BrushBorder}"/>
      <Setter Property="BorderThickness" Value="0,0,0,1"/>
      <Setter Property="Padding" Value="10,6"/>
      <Setter Property="FontWeight" Value="SemiBold"/>
    </Style>

    <Style x:Key="AetherDataGridCell" TargetType="DataGridCell">
      <Setter Property="Foreground" Value="{StaticResource BrushOnSurface}"/>
      <Setter Property="Background" Value="Transparent"/>
      <Setter Property="BorderBrush" Value="Transparent"/>
      <Setter Property="BorderThickness" Value="1"/>
      <Setter Property="Padding" Value="8,4"/>
      <Style.Triggers>
        <Trigger Property="IsSelected" Value="True">
          <Setter Property="Background" Value="{StaticResource BrushPrimarySoft}"/>
          <Setter Property="Foreground" Value="{StaticResource BrushOnSurface}"/>
          <Setter Property="BorderBrush" Value="{StaticResource BrushAccent}"/>
        </Trigger>
      </Style.Triggers>
    </Style>

    <Style TargetType="GroupBox">
      <Setter Property="Foreground" Value="{StaticResource BrushAccent}"/>
      <Setter Property="BorderBrush" Value="{StaticResource BrushBorder}"/>
      <Setter Property="BorderThickness" Value="1"/>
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
        <CheckBox x:Name="ChkDryRun" Content="Dry-Run (Sicherer Vorschau-Modus)" IsChecked="True" VerticalAlignment="Center" Margin="0,0,12,0" Foreground="#FBBF24" FontWeight="SemiBold" AutomationProperties.Name="Dry-Run Vorschau-Modus"/>
        <Button x:Name="BtnElevate" Content="Als Admin neu starten" AutomationProperties.Name="Als Administrator neu starten"/>
      </StackPanel>
    </DockPanel>

    <!-- Main Tabs -->
    <TabControl Grid.Row="1" Background="#121922" BorderBrush="#2B3948">

      <!-- TAB 1: BACKUP -->
      <TabItem Header="  1. _Backup (Sicherung)  ">
        <ScrollViewer VerticalScrollBarVisibility="Auto">
        <StackPanel Margin="14">
          <TextBlock Text="Schritt 1: Wichtige Windows-Ordner vor der Partitionierung sichern (Robocopy)" FontSize="15" FontWeight="SemiBold" Foreground="#E8EFF7" Margin="0,0,0,8"/>
          <WrapPanel Margin="0,4,0,10">
            <CheckBox x:Name="ChkBackupDesktop" Content="Desktop" IsChecked="True" MinWidth="150"/>
            <CheckBox x:Name="ChkBackupDocuments" Content="Dokumente" IsChecked="True" MinWidth="150"/>
            <CheckBox x:Name="ChkBackupPictures" Content="Bilder" IsChecked="False" MinWidth="150"/>
            <CheckBox x:Name="ChkBackupDownloads" Content="Downloads" IsChecked="False" MinWidth="150"/>
          </WrapPanel>
          <DockPanel Margin="0,4">
            <TextBlock Text="Zusätzlicher Ordner:" Width="140" VerticalAlignment="Center" Foreground="#E8EFF7"/>
            <Button x:Name="BtnBrowseExtraSrc" Content="Auswählen..." DockPanel.Dock="Right"/>
            <TextBox x:Name="TxtExtraSrc" AutomationProperties.Name="Zusätzlicher Backup-Quellordner"/>
          </DockPanel>
          <DockPanel Margin="0,8">
            <TextBlock Text="Backup-Zielordner:" Width="140" VerticalAlignment="Center" Foreground="#E8EFF7"/>
            <Button x:Name="BtnBrowseBackupDest" Content="Ziel wählen..." DockPanel.Dock="Right"/>
            <TextBox x:Name="TxtBackupDest" Text="D:\AetherOS-Backup" AutomationProperties.Name="Backup-Zielordner"/>
          </DockPanel>
          <StackPanel Orientation="Horizontal" Margin="0,12,0,0">
            <Button x:Name="BtnRunBackup" Content="Backup starten" Style="{StaticResource PrimaryButton}" AutomationProperties.Name="Backup starten"/>
          </StackPanel>
        </StackPanel>
        </ScrollViewer>
      </TabItem>

      <!-- TAB 2: PARTITION -->
      <TabItem Header="  2. _Partition aufteilen (Dual-Boot)  ">
        <Grid Margin="14">
          <Grid.RowDefinitions>
            <RowDefinition Height="Auto"/>
            <RowDefinition Height="*"/>
            <RowDefinition Height="Auto"/>
            <RowDefinition Height="Auto"/>
          </Grid.RowDefinitions>
          <DockPanel Grid.Row="0" Margin="0,0,0,8">
            <TextBlock Text="Schritt 2: Windows-Partition sicher verkleinern, um unzugeordneten Platz für AetherOS zu schaffen" FontSize="14" FontWeight="SemiBold" Foreground="#E8EFF7" VerticalAlignment="Center"/>
            <Button x:Name="BtnRefreshDisks" Content="Laufwerke aktualisieren" DockPanel.Dock="Right"/>
          </DockPanel>

          <DataGrid x:Name="GridPartitions" Grid.Row="1" AutoGenerateColumns="True" IsReadOnly="True"
                    Background="#070B10" Foreground="#E8EFF7"
                    RowBackground="#121922" AlternatingRowBackground="#18222E"
                    HorizontalGridLinesBrush="#2B3948" VerticalGridLinesBrush="Transparent"
                    BorderBrush="#2B3948" BorderThickness="1" HeadersVisibility="Column"
                    ColumnHeaderStyle="{StaticResource AetherColumnHeader}"
                    CellStyle="{StaticResource AetherDataGridCell}"
                    SelectionMode="Single" Margin="0,4,0,10"
                    AutomationProperties.Name="Partitionsübersicht"/>

          <StackPanel Grid.Row="2" Orientation="Horizontal" VerticalAlignment="Center" Margin="0,4">
            <TextBlock Text="Platz für AetherOS (GB):" Foreground="#E8EFF7" VerticalAlignment="Center" Margin="0,0,8,0"/>
            <TextBox x:Name="TxtShrinkGB" Text="64" Width="70" VerticalContentAlignment="Center" AutomationProperties.Name="Größe in Gigabyte"/>
            <Button x:Name="BtnPreset32" Content="32 GB"/>
            <Button x:Name="BtnPreset64" Content="64 GB"/>
            <Button x:Name="BtnPreset128" Content="128 GB"/>
            <Button x:Name="BtnCheckShrink" Content="Plan prüfen" Margin="16,4,4,4"/>
            <Button x:Name="BtnExecuteShrink" Content="Partition jetzt verkleinern" Style="{StaticResource WarningButton}" AutomationProperties.Name="Partition verkleinern"/>
          </StackPanel>

          <TextBlock x:Name="LblShrinkPlan" Grid.Row="3" Text="Tipp: Wähle eine Partition (z.B. C:) und klicke auf 'Plan prüfen'. Mindestens 20 GB bleiben immer für Windows reserviert."
                     Foreground="#7DD3FC" Margin="0,8,0,0" TextWrapping="Wrap"/>
        </Grid>
      </TabItem>

      <!-- TAB 3: OPTIONS (CHRIS TITUS STYLE) -->
      <TabItem Header="  3. AetherOS Au_swahl (Presets)  ">
        <ScrollViewer VerticalScrollBarVisibility="Auto">
        <StackPanel Margin="14">
          <TextBlock Text="Schritt 3: Wähle deine AetherOS-Module per Klick (erzeugt aetheros-preseed.env + .json)" FontSize="15" FontWeight="SemiBold" Foreground="#E8EFF7" Margin="0,0,0,8"/>
          <WrapPanel Margin="0,0,0,12">
            <TextBlock Text="Schnell-Presets:" VerticalAlignment="Center" Margin="0,0,8,0" Foreground="#96A8BC"/>
            <Button x:Name="BtnPresetRecommended" Content="Empfohlen (Desktop + DE + Ollama)"/>
            <Button x:Name="BtnPresetMinimal" Content="Minimal (TUI / Leichtgewicht)"/>
            <Button x:Name="BtnPresetDev" Content="Dev-Workstation (Desktop + Podman + qwen3-coder)"/>
          </WrapPanel>

          <Grid>
            <Grid.ColumnDefinitions>
              <ColumnDefinition Width="*"/>
              <ColumnDefinition Width="*"/>
            </Grid.ColumnDefinitions>

            <GroupBox Grid.Column="0" Header="Desktop &amp; Eingabe" Margin="0,0,8,0" Padding="8">
              <StackPanel>
                <CheckBox x:Name="ChkOptDesktop" Content="Wayland Desktop (Sway + Waybar + Foot + Fuzzel)" IsChecked="True"/>
                <StackPanel Orientation="Horizontal" Margin="4,8,0,0">
                  <TextBlock Text="Tastaturlayout:" Width="120" VerticalAlignment="Center" Foreground="#E8EFF7"/>
                  <ComboBox x:Name="CmbKeymap" Width="160" SelectedIndex="0" AutomationProperties.Name="Tastaturlayout">
                    <ComboBoxItem Content="de"/>
                    <ComboBoxItem Content="us"/>
                    <ComboBoxItem Content="ch"/>
                    <ComboBoxItem Content="at"/>
                  </ComboBox>
                </StackPanel>
              </StackPanel>
            </GroupBox>

            <GroupBox Grid.Column="1" Header="KI &amp; Container-Stack" Margin="8,0,0,0" Padding="8">
              <StackPanel>
                <CheckBox x:Name="ChkOptOllama" Content="Ollama lokale KI-Runtime installieren" IsChecked="True"/>
                <CheckBox x:Name="ChkOptPodman" Content="Rootless Podman (Subagent-Container)" IsChecked="False"/>
                <CheckBox x:Name="ChkOptChroma" Content="ChromaDB Vektor-Backend (optional)" IsChecked="False"/>
                <StackPanel Orientation="Horizontal" Margin="4,8,0,0">
                  <TextBlock Text="Start-Modell:" Width="120" VerticalAlignment="Center" Foreground="#E8EFF7"/>
                  <ComboBox x:Name="CmbModel" Width="180" SelectedIndex="1" AutomationProperties.Name="Ollama Start-Modell">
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
            <TextBlock Text="Speicherort (z.B. USB-Stick):" Width="180" VerticalAlignment="Center" Foreground="#E8EFF7"/>
            <Button x:Name="BtnBrowsePreseedDir" Content="Ordner wählen..." DockPanel.Dock="Right"/>
            <TextBox x:Name="TxtPreseedDir" AutomationProperties.Name="Speicherort für Preseed"/>
          </DockPanel>

          <StackPanel Orientation="Horizontal" Margin="0,12,0,0">
            <Button x:Name="BtnExportPreseed" Content="Auswahl speichern (aetheros-preseed.env + .json)" Style="{StaticResource PrimaryButton}"/>
          </StackPanel>
        </StackPanel>
        </ScrollViewer>
      </TabItem>

      <!-- TAB 4: ISO & REBOOT -->
      <TabItem Header="  4. ISO _verifizieren &amp; Neustart  ">
        <ScrollViewer VerticalScrollBarVisibility="Auto">
        <StackPanel Margin="14">
          <TextBlock Text="Schritt 4: Live-ISO verifizieren und direkt ins UEFI/Boot-Menü neu starten" FontSize="15" FontWeight="SemiBold" Foreground="#E8EFF7" Margin="0,0,0,10"/>
          <DockPanel Margin="0,4">
            <TextBlock Text="AetherOS ISO-Datei:" Width="150" VerticalAlignment="Center" Foreground="#E8EFF7"/>
            <Button x:Name="BtnBrowseIso" Content="ISO wählen..." DockPanel.Dock="Right"/>
            <TextBox x:Name="TxtIsoPath" AutomationProperties.Name="AetherOS ISO-Dateipfad"/>
          </DockPanel>
          <StackPanel Orientation="Horizontal" Margin="0,10">
            <Button x:Name="BtnVerifyIso" Content="SHA-256 gegen SHA256SUMS prüfen" Style="{StaticResource PrimaryButton}"/>
            <Button x:Name="BtnRebootUefi" Content="In UEFI / Boot-Menü neu starten" Style="{StaticResource DangerButton}" Margin="16,4,4,4"/>
          </StackPanel>
          <Border x:Name="BrdIsoStatus" Background="#070B10" BorderBrush="#2B3948" BorderThickness="1" Padding="10" Margin="0,6,0,0">
            <TextBlock x:Name="LblIsoStatus" Text="Status: Noch keine ISO geprüft (Fail-Closed: fehlende SHA256SUMS gilt als NICHT verifiziert)." TextWrapping="Wrap" Foreground="#96A8BC"/>
          </Border>
          <Border Background="#070B10" BorderBrush="#2B3948" BorderThickness="1" Padding="10" Margin="0,10,0,0">
            <TextBlock TextWrapping="Wrap" Foreground="#E8EFF7">
              Nach dem Booten vom AetherOS Live-USB-Stick brauchst du keinen einzigen Shell-Befehl auswendig:
              Im AetherOS Live Hub einfach [6] -> [c] ("Apply Windows Installer Preseed") drücken – alle hier gewählten Optionen (DE-Tastatur, Sway Desktop, Ollama, Podman) werden automatisch eingerichtet.
            </TextBlock>
          </Border>
        </StackPanel>
        </ScrollViewer>
      </TabItem>

    </TabControl>

    <!-- Live Log -->
    <GroupBox Grid.Row="2" Header="Status &amp; Aktivitätsprotokoll" Margin="0,10,0,0">
      <TextBox x:Name="TxtLog" IsReadOnly="True" TextWrapping="Wrap" VerticalScrollBarVisibility="Auto"
               FontFamily="Consolas" FontSize="12" Background="#070B10" Foreground="#4ADE80" BorderThickness="0"
               AutomationProperties.Name="Status und Aktivitätsprotokoll"/>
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
$BrdIsoStatus       = Find-Ctrl "BrdIsoStatus"
$LblIsoStatus       = Find-Ctrl "LblIsoStatus"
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
    if ([string]::IsNullOrWhiteSpace($script:ScriptPath)) {
        Write-UiLog "[ERROR] Skriptpfad konnte nicht ermittelt werden."
        return
    }
    Start-Process powershell.exe -Verb RunAs -ArgumentList "-NoProfile -ExecutionPolicy Bypass -STA -File `"$($script:ScriptPath)`""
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
        $BrdIsoStatus.BorderBrush = [Windows.Media.BrushConverter]::new().ConvertFromString("#4ADE80")
        $LblIsoStatus.Foreground = [Windows.Media.BrushConverter]::new().ConvertFromString("#4ADE80")
        $LblIsoStatus.Text = "VERIFIED: $($res.Message)"
        Write-UiLog "[OK] VERIFIED: $($res.Message)"
    } else {
        $BrdIsoStatus.BorderBrush = [Windows.Media.BrushConverter]::new().ConvertFromString("#F87171")
        $LblIsoStatus.Foreground = [Windows.Media.BrushConverter]::new().ConvertFromString("#F87171")
        $LblIsoStatus.Text = "UNVERIFIED / BLOCKED: $($res.Message)"
        Write-UiLog "[ERROR] UNVERIFIED: $($res.Message)"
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
