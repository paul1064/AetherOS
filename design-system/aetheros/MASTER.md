# AetherOS Design System — MASTER Specification

> [!CAUTION]
> **Hard Veto Gate Active (`#9` — Justitia `🔴 VETO` on v0.13.0):**
> All live source directories (`lib/`, `desktop/`, `windows/`, `agents/`, `config/`, `iso/`, `tests/`) are locked pending a human Presiding Judge decision (**Sovereign 63%**). This folder (`design-system/aetheros/`) is a **non-destructive design & preview specification** only.

## 1. 5-Domain Synthesis (`/ui-ux-pro-max` Lv. 1–Lv. 4)

| Domain | Decision | Rationale |
|---|---|---|
| **Active UI Stacks** | Vanilla HTML/CSS/JS (Zero-dep, CSP `default-src 'none'`), Waybar GTK3 CSS, Windows WPF XAML (`net` / PowerShell STA), Python Text TUI | Detected directly from `desktop/desk/`, `desktop/waybar/`, `windows/`, and `lib/aether_desk.py`. Zero external frameworks or build steps required. |
| **Product Archetype** | **Sovereign Local-First Agentic OS Shell** | Combines an instant keyboard-driven command palette, strict governance approval states, offline-capable swarm artifacts in sandboxed iframes, and a Windows dual-boot companion installer. |
| **Visual Style** | **Tactical Obsidian & Daylight Precision** | Hardware-console clarity using solid tonal elevation (`surface-sunken` -> `surface` -> `surface-elevated` -> `surface-overlay`), crisp 1px borders, calibrated cyan signal accent (`#38BDF8` dark / `#0369A1` light), zero purple/pink gradients, and **zero heavy backdrop-blur**. |
| **Accessible Color Palette** | Semantic Dark (default) + Light themes | Every text pair achieves `>= 5.17:1` (exceeds WCAG AA `4.5:1`) and every control border / focus ring achieves `>= 3.72:1` (exceeds WCAG 1.4.11 `3.0:1`) in **both** themes. See Section 3. |
| **Typography Pairing** | Offline System UI Sans + Nerd/System Mono + CJK Fallbacks | Zero web-font requests (preserves `APP_CSP` and `https://`-free offline invariant). Monospace reserved for commands, slugs, timers, BPM, CPU/RAM metrics (`font-variant-numeric: tabular-nums`), and logs. |
| **Layout / Page Pattern** | **Dense App-Shell Workspace** | Fixed bottom taskbar (`48px`), responsive workspace HUD grid (status strip + quick-start actions + active surface hint), centered command palette overlay, anchored Start Menu & Jobs Drawer, and draggable/maximizable sandboxed app window. |

## 2. Three-Axis Design Dials

| Dial | Value (`1–10`) | Behavioral Contract |
|---|---|---|
| `variance` | **6** | Balanced precision layout: calm 3-column HUD grid on wide screens collapsing cleanly to 1–2 columns on smaller viewports while keeping keyboard/DOM reading order strictly linear. |
| `motion` | **3** | Restrained micro-interactions (`--motion-fast: 100ms`, `--motion-enter: 160ms`, `--motion-exit: 110ms`, exit faster than enter). Compositor-only (`transform`, `opacity`). Fully zeroed under `prefers-reduced-motion: reduce`. |
| `density` | **8** | Compact OS/ops scale (`4px`, `8px`, `12px`, `16px`, `24px`, `32px`). **Hard invariant (`density >= 7`):** App-shell layout enforced; `backdrop-filter: blur(...)` banned on dense panels and overlays. |

## 3. Verified WCAG AA Contrast Matrix

Computed mathematically using WCAG 2.1 relative luminance (`tokens.json` / `tokens.css`).

### Dark Mode — Tactical Obsidian (Default)

| Token Pair | Hex Values | Ratio | Requirement | Status |
|---|---|---|---|---|
| `on-surface` / `surface` | `#E8EFF7` / `#0B1016` | **16.47:1** | `4.5:1` | PASS |
| `on-surface` / `surface-elevated` | `#E8EFF7` / `#121922` | **15.25:1** | `4.5:1` | PASS |
| `on-surface` / `surface-overlay` | `#E8EFF7` / `#18222E` | **13.86:1** | `4.5:1` | PASS |
| `on-surface` / `surface-sunken` | `#E8EFF7` / `#070B10` | **17.02:1** | `4.5:1` | PASS |
| `muted` / `surface` | `#96A8BC` / `#0B1016` | **7.84:1** | `4.5:1` | PASS |
| `muted` / `surface-elevated` | `#96A8BC` / `#121922` | **7.26:1** | `4.5:1` | PASS |
| `muted` / `surface-overlay` | `#96A8BC` / `#18222E` | **6.60:1** | `4.5:1` | PASS |
| `muted` / `surface-sunken` | `#96A8BC` / `#070B10` | **8.10:1** | `4.5:1` | PASS |
| `on-primary` / `primary` | `#06131E` / `#38BDF8` | **8.76:1** | `4.5:1` | PASS |
| `on-primary` / `primary-hover` | `#06131E` / `#7DD3FC` | **11.25:1** | `4.5:1` | PASS |
| `primary` / `surface` | `#38BDF8` / `#0B1016` | **8.91:1** | `4.5:1` | PASS |
| `primary` / `surface-elevated` | `#38BDF8` / `#121922` | **8.25:1** | `4.5:1` | PASS |
| `primary` / `primary-soft` | `#38BDF8` / `#102B3D` | **6.83:1** | `4.5:1` | PASS |
| `on-surface` / `primary-soft` | `#E8EFF7` / `#102B3D` | **12.63:1** | `4.5:1` | PASS |
| `success` / `surface-elevated` | `#4ADE80` / `#121922` | **10.15:1** | `4.5:1` | PASS |
| `on-success` / `success` | `#052010` / `#4ADE80` | **9.87:1** | `4.5:1` | PASS |
| `warning` / `surface-elevated` | `#FBBF24` / `#121922` | **10.59:1** | `4.5:1` | PASS |
| `on-warning` / `warning` | `#1F1402` / `#FBBF24` | **10.85:1** | `4.5:1` | PASS |
| `danger` / `surface-elevated` | `#F87171` / `#121922` | **6.39:1** | `4.5:1` | PASS |
| `on-danger` / `danger` | `#260808` / `#F87171` | **6.77:1** | `4.5:1` | PASS |
| `accent-teal` / `surface-elevated` | `#2DD4BF` / `#121922` | **9.50:1** | `4.5:1` | PASS |
| `on-primary` / `accent-teal` | `#06131E` / `#2DD4BF` | **10.08:1** | `4.5:1` | PASS |
| `border-strong` / `surface` (UI) | `#647C96` / `#0B1016` | **4.42:1** | `3.0:1` | PASS |
| `border-strong` / `surface-elevated` (UI) | `#647C96` / `#121922` | **4.10:1** | `3.0:1` | PASS |
| `border-strong` / `surface-overlay` (UI) | `#647C96` / `#18222E` | **3.72:1** | `3.0:1` | PASS |
| `focus-ring` / `surface-elevated` (UI) | `#7DD3FC` / `#121922` | **10.60:1** | `3.0:1` | PASS |
| `focus-ring` / `surface-overlay` (UI) | `#7DD3FC` / `#18222E` | **9.64:1** | `3.0:1` | PASS |

### Light Mode — Daylight Precision

| Token Pair | Hex Values | Ratio | Requirement | Status |
|---|---|---|---|---|
| `on-surface` / `surface` | `#0F172A` / `#F3F6FA` | **16.47:1** | `4.5:1` | PASS |
| `on-surface` / `surface-elevated` | `#0F172A` / `#FFFFFF` | **17.85:1** | `4.5:1` | PASS |
| `on-surface` / `surface-sunken` | `#0F172A` / `#E7EDF4` | **15.15:1** | `4.5:1` | PASS |
| `muted` / `surface` | `#475569` / `#F3F6FA` | **6.99:1** | `4.5:1` | PASS |
| `muted` / `surface-elevated` | `#475569` / `#FFFFFF` | **7.58:1** | `4.5:1` | PASS |
| `muted` / `surface-sunken` | `#475569` / `#E7EDF4` | **6.43:1** | `4.5:1` | PASS |
| `on-primary` / `primary` | `#FFFFFF` / `#0369A1` | **5.93:1** | `4.5:1` | PASS |
| `on-primary` / `primary-hover` | `#FFFFFF` / `#075985` | **7.56:1** | `4.5:1` | PASS |
| `primary` / `surface` | `#0369A1` / `#F3F6FA` | **5.47:1** | `4.5:1` | PASS |
| `primary` / `surface-elevated` | `#0369A1` / `#FFFFFF` | **5.93:1** | `4.5:1` | PASS |
| `primary` / `primary-soft` | `#0369A1` / `#E0F2FE` | **5.17:1** | `4.5:1` | PASS |
| `on-surface` / `primary-soft` | `#0F172A` / `#E0F2FE` | **15.56:1** | `4.5:1` | PASS |
| `success` / `surface-elevated` | `#166534` / `#FFFFFF` | **7.13:1** | `4.5:1` | PASS |
| `warning` / `surface-elevated` | `#92400E` / `#FFFFFF` | **7.09:1** | `4.5:1` | PASS |
| `danger` / `surface-elevated` | `#B91C1C` / `#FFFFFF` | **6.47:1** | `4.5:1` | PASS |
| `accent-teal` / `surface-elevated` | `#0F766E` / `#FFFFFF` | **5.47:1** | `4.5:1` | PASS |
| `border-strong` / `surface` (UI) | `#64748B` / `#F3F6FA` | **4.39:1** | `3.0:1` | PASS |
| `border-strong` / `surface-elevated` (UI) | `#64748B` / `#FFFFFF` | **4.76:1** | `3.0:1` | PASS |
| `focus-ring` / `surface-elevated` (UI) | `#0284C7` / `#FFFFFF` | **4.10:1** | `3.0:1` | PASS |

## 4. Offline Typography Stack

- **Heading & Body**: `"Segoe UI", "Noto Sans", "Liberation Sans", "PingFang SC", "Hiragino Sans", "Microsoft YaHei", "Malgun Gothic", system-ui, sans-serif`
  - Covers Windows, Linux/Wayland (`Noto Sans` / `Liberation Sans`), and CJK (`zh-Hans`, `zh-Hant`, `ja`, `ko`) with zero external fetches.
- **Monospace**: `"JetBrainsMono Nerd Font", "Cascadia Mono", "DejaVu Sans Mono", "Liberation Mono", "Noto Sans Mono", ui-monospace, monospace`
  - Used for command strings, slugs, timestamps, telemetry counters, BPM, and logs with `font-variant-numeric: tabular-nums`.

## 5. Full UI/UX Audit Across All 4 Surfaces (Read-Only Findings)

### (a) Aether Desk Web-Shell — `desktop/desk/index.html`

| Severity | Finding | Current Value / Line | Remediation (Previewed in `preview.html`) |
|---|---|---|---|
| **High** | Control border fails WCAG 1.4.11 (`3:1`) | `#334250` on `#24303a` = **1.31:1** | Use `--color-border-strong` (`4.10:1` dark, `4.76:1` light) for interactive boundaries. |
| **High** | Invisible keyboard focus | `#palette-input` sets `outline: none;` with no `:focus-visible` style | Explicit `2px solid var(--color-focus-ring)` with `outline-offset: 2px` on all controls. |
| **High** | Missing ARIA combobox/listbox contract | `#palette-input` & `#match-list` are plain `<input>`/`<div>`; `.match` rows cannot be clicked | `role="combobox"`, `aria-expanded`, `aria-controls="match-list"`, `aria-activedescendant`, `role="listbox"`/`role="option"`, `aria-selected`, click-to-run. |
| **High** | Incomplete keyboard dismissal & IME safety | `Escape` skips `#drawer` (only overlay/start/appWindow); Enter ignores `event.isComposing` | Close top-most open layer (`overlay` -> `start-menu` -> `drawer` -> `app-window`), guard IME composition, restore focus to trigger. |
| **Medium** | No Light mode or theme toggle | Hardcoded `color-scheme: dark` | `[data-theme="dark"|"light"]` toggle with `localStorage` persistence + `prefers-color-scheme` fallback. |
| **Medium** | Empty desktop & weak hierarchy | Two plain `<p class="hint">` paragraphs; no quick-launch chips or status cards | Tactical HUD grid: Mode, Swarm Engine, Active Jobs cards + clickable quick-start chips (`4x16 Step-Sequencer 909 + 303`, `aether-verify`, `aether-status`, `df -h`). |
| **Medium** | Missing `aria-expanded` / `aria-live` | `#start-btn`, `#job-badge`, `#app-max`, status texts lack live/state semantics | Bind `aria-expanded` dynamically; use `aria-live="polite"` on status & match meta. |
| **Medium** | Touch, RTL, Motion & Window Clamp | No `@media (pointer: coarse)` (`44px`), no `prefers-reduced-motion`, physical `left`/`right`/`margin-left`, unbounded drag right/bottom, white iframe background `#fff` | Use logical CSS properties (`inset-inline-*`, `margin-inline-*`, `padding-inline`), `44px` coarse targets, clamp drag inside viewport, use `--color-surface-sunken` on `#app-frame`. |
| **Low** | Polling clock on hidden tab | `setInterval(tick, 1000)` runs unconditionally while hidden | Skip DOM updates when `document.hidden` is true; update immediately on `visibilitychange`. |

### (b) Sandboxed `Aether 909+303` Step-Sequencer — `desktop/desk/sequencer.html`

| Severity | Finding | Current Value / Line | Remediation (see `pages/sequencer.md`) |
|---|---|---|---|
| **High** | Full DOM teardown every 140ms tick | `grid.replaceChildren()` inside `render()` destroys all 64 `<button>` nodes every beat | Build 64 buttons once; toggle `.on`, `.play`, and `aria-pressed` in place to preserve keyboard focus and eliminate GC/layout churn. |
| **High** | Zero accessible step semantics | 64 unlabeled `<button class="step">` (`28×28px`), no `aria-pressed`, no focus ring | `aria-label="Kick Step 1"` + `aria-pressed="true|false"`, visible `:focus-visible`, `44×44px` on `pointer: coarse`. |
| **High** | Unbounded/clicking audio & fixed tempo | Fixed `140ms` interval (~107 BPM), no master gain clamp/envelope, no pause when `document.hidden` | Master `GainNode <= 0.12`, short attack/release ramp, BPM slider (`90–165`), track Mute, Clear, Presets, clean stop on unmount/hidden. |
| **Medium** | Flat ungrouped grid & low border contrast | `#334250` on `#24303a` = **1.31:1**; no 4×4 bar grouping | Group steps into 4×4 beats with subtle downbeat separator and distinct semantic track colors (`Kick`, `Hat`, `303 A`, `303 B`). |
| **Medium** | Missing vector transport icons | Plain text `"Play"` / `"Stop"` buttons | Inline vector SVGs (`viewBox="0 0 24 24"`, `aria-hidden="true"`). |

### (c) Wayland Waybar — `desktop/waybar/style.css`

| Severity | Finding | Current Value | Remediation (see `pages/desk-shell.md`) |
|---|---|---|---|
| **Medium** | Translucent glass style conflicts with `density: 8` | `rgba(15, 23, 42, 0.88)` / `rgba(30, 41, 59, 0.9)` rounded `999px` pills | Use solid GTK `@define-color` tokens mirroring `tokens.css` (`#0b1016`, `#121922`, `#18222e`), crisp `4px–6px` radii, and 1px hairline borders. |
| **Medium** | Missing state classes & active indicator | No `#battery.warning`/`.critical`, `#network.disconnected`, `#cpu.warning`, `#custom-api.offline` | Add semantic status colors (`--color-success`, `--color-warning`, `--color-danger`) plus bottom `2px` solid accent border on focused workspace (color-blind safe). |
| **Low** | Missing font fallbacks | `"JetBrainsMono Nerd Font", "DejaVu Sans Mono", monospace` | Insert `"Liberation Mono", "Noto Sans Mono"` before `monospace`. |

### (d) Windows WPF Dual-Boot Companion & Python TUI — `windows/aetheros-win-installer.ps1` & `lib/aether_desk.py`

| Severity | Finding | Measured Value | Remediation (see `pages/windows-companion.md`) |
|---|---|---|---|
| **High** | Primary CTA buttons fail WCAG AA | `#F8FAFC` on `#0284C7` = **3.91:1** | Switch to `#FFFFFF` on `#0369A1` (**5.93:1**) or `#06131E` on `#38BDF8` (**8.76:1**). |
| **High** | WPF `TabItem` / `ComboBox` / `DataGrid` header contrast collapse | Inherited `#E2E8F0` on Aero light `#F0F0F0` = **1.08:1**; `#000000` on `#1E293B` = **1.44:1**; `#0F172A` on `#1E293B` = **1.22:1**; `GridPartitions` forces light rows `#E2E8F0`/`#CBD5E1` inside dark shell with no `ColumnHeaderStyle` | Explicit dark `ControlTemplate`/styles for `TabItem`, `DataGridColumnHeader`, `DataGridCell` (selection state), `ComboBox`, `ComboBoxItem`, and dark `FocusVisualStyle`. |
| **High** | Security/UX gap on Tab 4 (VETO `#9`) | Fail-Open `Valid = $true` without `SHA256SUMS` makes unverified ISOs appear green `[OK]` | Display three distinct non-ambiguous states (`VERIFIED`, `UNVERIFIED / BLOCKED`, `MISMATCH`); never render green for missing checksums. |
| **Medium** | Implicit cyan border on destructive buttons | `Style TargetType="Button"` sets `BorderBrush="#38BDF8"` globally | Override warning (`#FBBF24`) / danger (`#F87171`) borders on `BtnExecuteShrink` & `BtnRebootUefi`. |
| **Medium** | WPF DPI / Scroll & Event Scope bug | Fixed `Width="150"` checkboxes, no `ScrollViewer`; `$MyInvocation.MyCommand.Path` uncached in `BtnElevate` (`:300-301` per `#9`) | Wrap tabs in `ScrollViewer`, use `MinWidth`, add `AutomationProperties.Name`, and cache `$ScriptPath` at script scope after VETO unlock. |
| **Low** | Python TUI (`lib/aether_desk.py`) | Plain ASCII, fixed `78` cap, no color-safe semantic status tags | Optional `NO_COLOR`-aware ANSI badges (`[OK]`, `[WAIT]`, `[ERR]`), line clamping, grouped keybinding legend (preserving `Aether Desk`, `df -h`, `disk usage check` test strings). |

## 6. Security & Governance Alignment (from Justitia `#9`)

1. **No Live Edits Under `🔴 VETO`:** Design files stay strictly inside `design-system/aetheros/`. Live application requires Presiding Judge approval (`Apply conditions`) + the 3 surgical fixes documented in `#9`:
   - `lib/aether_palette.py:118,192-214`: remove `.exe` direct launch & free `shutil.which`, restrict `find_local_command` to `LOCAL_COMMANDS`, move `looks_like_shell` (`:235`) earlier.
   - `lib/aether_api_app.py:119,174-182,418-425`: strict `Host`/`Origin`/`Sec-Fetch-Site` allowlist on `/local/desk-session` (remove `"testclient"`), `image_name` allowlist on `POST /meta/jobs`, line-bound `Exited` check in `agents/meta/meta_agent.py:210`.
   - `windows/aetheros-win-installer-core.ps1:202-209`: Fail-Closed (`Valid = $false`) when `SHA256SUMS` is missing (+ `$ScriptPath` cache in `windows/aetheros-win-installer.ps1:300-301`).
2. **Preserved Sandbox Invariants:** `APP_CSP` (`default-src 'none'; connect-src 'none'`), `iframe sandbox="allow-scripts allow-downloads"` without `allow-same-origin`, `replaceChildren()` (no HTML string injection), `0o600` token + `hmac.compare_digest`, `deny-by-default` policy, WPF Dry-Run default.

## 7. Governance Rules (Master + Page Overrides)

- Global source of truth: `design-system/aetheros/MASTER.md`, `tokens.json`, `tokens.css`.
- Page-specific overrides (never duplicate global tokens; only declare deltas):
  - [`pages/desk-shell.md`](pages/desk-shell.md) — Web-Shell & Waybar GTK3 CSS mapping.
  - [`pages/sequencer.md`](pages/sequencer.md) — Sandboxed `Aether 909+303` Step-Sequencer spec.
  - [`pages/windows-companion.md`](pages/windows-companion.md) — WPF XAML fixes & Python TUI improvements.
- Non-destructive verification artifact: [`preview.html`](preview.html) (single-file, zero external requests, drop-in compatible with `tests/test_desk.py` invariants).
