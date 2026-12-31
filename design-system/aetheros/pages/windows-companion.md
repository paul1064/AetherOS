# Page Override: Windows WPF Dual-Boot Companion & Python TUI

Inherits all global tokens, typography, and WCAG contrast requirements from [`../MASTER.md`](../MASTER.md).

> [!NOTE]
> **Status:** WPF-Fixes live ausgerollt in `windows/aetheros-win-installer.ps1` (nach Judge-Freigabe in `#16`: `#0369A1` Primary-Buttons, dunkle `TabItem`/`ComboBox`/`DataGrid`/`DataGridColumnHeader`-Templates, sichtbarer `FocusVisualStyle`, `ScrollViewer`, `AutomationProperties.Name`, `$script:ScriptPath`-Cache, Fail-Closed Tab-4-Banner). `windows/aetheros-win-installer-core.ps1` liegt bei `sec-fixer`; `lib/aether_desk.py` bleibt als Spezifikation unverändert.

## 1. Windows WPF XAML Remediation Spec (`windows/aetheros-win-installer.ps1`)

### Confirmed Contrast & Control-Template Bugs

1. **Primary Action Buttons (`BtnRunBackup`, `BtnExportPreseed`, `BtnVerifyIso`):**
   - Current: `#F8FAFC` on `#0284C7` = **3.91:1** (FAILS WCAG AA `4.5:1`).
   - Fix: Background `#0369A1`, Foreground `#FFFFFF` (**5.93:1**), BorderBrush `#38BDF8`, Hover `#075985` (**7.56:1**).
2. **`GridPartitions` DataGrid (Tab 2):**
   - Current: `Background="#0F172A" Foreground="#0F172A" RowBackground="#E2E8F0" AlternatingRowBackground="#CBD5E1"` with **no** `ColumnHeaderStyle` or `CellStyle`. Causes harsh white table patch inside dark window, inconsistent default Windows header chrome, and broken selection contrast.
   - Fix: Full dark-mode DataGrid aligned with `tokens.css`:
     - `Background="#070B10"` (`surface-sunken`)
     - `RowBackground="#121922"` (`surface-elevated`)
     - `AlternatingRowBackground="#18222E"` (`surface-overlay`)
     - `Foreground="#E8EFF7"` (`on-surface`, **15.25:1** / **13.86:1**)
     - `ColumnHeaderStyle`: Background `#0B1016`, Foreground `#96A8BC` (**7.84:1**), `FontWeight="SemiBold"`, bottom border `#2B3948` (`1px`), padding `8,6`.
     - `CellStyle` trigger `IsSelected="True"`: Background `#102B3D`, Foreground `#E8EFF7` (**12.63:1**), BorderBrush `#38BDF8`.
     - `HorizontalGridLinesBrush="#2B3948"`, `VerticalGridLinesBrush="Transparent"`.
3. **`TabControl` / `TabItem` Headers:**
   - Current: No `TabItem` style; inherits `Foreground="#E2E8F0"` onto light Aero `#F0F0F0` tab (**1.08:1** unreadable) or renders black `#000000` on `#1E293B` (**1.44:1**).
   - Fix: Explicit `ControlTemplate` for `TabItem`:
     - Default: Background `#0B1016`, Foreground `#96A8BC` (**7.84:1**), bottom border `2px Transparent`.
     - Selected: Background `#18222E`, Foreground `#E8EFF7` (**13.86:1**), bottom border `2px #38BDF8`.
     - Hover: Background `#121922`, Foreground `#E8EFF7`.
4. **`ComboBox` / `ComboBoxItem` (Tab 3):**
   - Current: Unstyled dark text risk (`#0F172A` on `#1E293B` = **1.22:1**) or white popup mismatch.
   - Fix: Explicit dark `ComboBox` & `ComboBoxItem` styling (`Background="#121922"`, `Foreground="#E8EFF7"`, `BorderBrush="#647C96"`, selected item `#102B3D`).
5. **Semantic Action Button Borders:**
   - Current: Implicit `Style TargetType="Button"` applies cyan `#38BDF8` border to every button, including destructive actions.
   - Fix: Keyed styles `PrimaryButton`, `WarningButton` (`BorderBrush="#FBBF24"`, `Background="#92400E"`, `Foreground="#FFFFFF"` = **7.09:1**), `DangerButton` (`BorderBrush="#F87171"`, `Background="#B91C1C"`, `Foreground="#FFFFFF"` = **6.47:1**).
6. **Keyboard Focus & DPI Resilience:**
   - Override `FocusVisualStyle` with a crisp `2px` `#7DD3FC` stroke (`10.60:1` on `#121922`) instead of default invisible black dotted rectangle.
   - Wrap Tabs 1, 3, and 4 inside `<ScrollViewer VerticalScrollBarVisibility="Auto">` so `125%` / `150%` Windows DPI scaling never clips controls.
   - Add `AutomationProperties.Name` to every input/button/grid, logical `TabIndex`, and access keys (`_B`, `_P`, `_S`, `_V`).
   - Respect Windows High Contrast (`SystemParameters.HighContrast`): fall back to `SystemColors` brushes when active.

### Proposed WPF Resource Snippet (Reference Only)

```xml
<SolidColorBrush x:Key="BrushSurface" Color="#0B1016"/>
<SolidColorBrush x:Key="BrushSunken" Color="#070B10"/>
<SolidColorBrush x:Key="BrushElevated" Color="#121922"/>
<SolidColorBrush x:Key="BrushOverlay" Color="#18222E"/>
<SolidColorBrush x:Key="BrushOnSurface" Color="#E8EFF7"/>
<SolidColorBrush x:Key="BrushMuted" Color="#96A8BC"/>
<SolidColorBrush x:Key="BrushBorderStrong" Color="#647C96"/>
<SolidColorBrush x:Key="BrushPrimary" Color="#0369A1"/>
<SolidColorBrush x:Key="BrushPrimarySoft" Color="#102B3D"/>
<SolidColorBrush x:Key="BrushFocus" Color="#7DD3FC"/>
<SolidColorBrush x:Key="BrushWarning" Color="#FBBF24"/>
<SolidColorBrush x:Key="BrushDanger" Color="#F87171"/>

<Style x:Key="AetherColumnHeader" TargetType="DataGridColumnHeader">
  <Setter Property="Background" Value="{StaticResource BrushSurface}"/>
  <Setter Property="Foreground" Value="{StaticResource BrushMuted}"/>
  <Setter Property="BorderBrush" Value="#2B3948"/>
  <Setter Property="BorderThickness" Value="0,0,0,1"/>
  <Setter Property="Padding" Value="10,6"/>
  <Setter Property="FontWeight" Value="SemiBold"/>
</Style>
```

### Justitia `#9` Security & UX Gates for Windows Companion

- **Tab 4 ISO Verification Fail-Closed (`windows/aetheros-win-installer-core.ps1:202-209`):** Current v0.13.0 returns `Valid = $true` when `SHA256SUMS` is missing (`[RED-LINE BLOCKER]`). Once unlocked, UI **must** render 3 mutually exclusive status banners:
  - `VERIFIED`: `#4ADE80` check icon + `"SHA-256 stimmt mit SHA256SUMS überein"`
  - `UNVERIFIED / BLOCKED`: `#F87171` shield-alert icon + `"SHA256SUMS fehlt — ISO nicht verifiziert"` (never green!)
  - `HASH MISMATCH`: `#F87171` error icon + `"Prüfsumme weicht ab — ISO nicht booten"`
- **`$ScriptPath` Elevation Scope (`windows/aetheros-win-installer.ps1:300-301`):** Cache `$script:ScriptPath = $MyInvocation.MyCommand.Path` at script top level before WPF `Add_Click` closures run so `BtnElevate` launches cleanly.
- **Dry-Run Default Preserved:** Keep `ChkDryRun.IsChecked = $true` with high-contrast warning badge (`#FBBF24` on `#0B1016` = **11.9:1**).

## 2. Python TUI Improvements (`lib/aether_desk.py`)

- **Preserve Test Strings:** Any future TUI polish must retain `"Aether Desk"`, `"df -h"`, `"disk usage check"`, and the `width >= 40` rule contract asserted by `tests/test_desk.py`.
- **Semantic Status Tags (Color-Blind & `NO_COLOR` Safe):**
  - `healthy=True` → `[OK]` (optional ANSI green when TTY + no `NO_COLOR`).
  - `healthy=False` → `[WARN]` / `[ERR]` (optional ANSI amber/red).
  - Pending proposal (`approved is None`) → `[APPROVAL REQUIRED]`; executed → `[DONE]`.
- **Line Truncation & Safe Wrapping:** Truncate `events`/`memories`/`command` cleanly to `width - 4` with ellipsis (`…`) so narrow `40–60` col terminals never shatter section borders.
- **Grouped Key Legend:** Separate safe navigation (`r refresh · q quit`) from mutation (`p prompt · a approve · x reject`) with a vertical divider `|`.
