# Page Override: Aether Desk Web-Shell & Waybar

> [!NOTE]
> **Status:** Live ausgerollt in `desktop/desk/index.html` und `desktop/waybar/style.css` (nach Judge-Freigabe „Beides zusammen“ in `#16`). Feinschliff aus `#13` umgesetzt: breiterer Chip #1 ohne `...`-Abschnitt bei `1440px`, `white-space: nowrap` für `?live=1` (Preview) bzw. bereinigte Live-Texte, `#match-list` `max-block-size: min(58vh, 460px)`, `#app-window` kompakt `min(490px, calc(100% - 88px))`.

Inherits all global tokens, typography, motion, and accessibility invariants from [`../MASTER.md`](../MASTER.md).

## 1. Web-Shell Layout Overrides (`desktop/desk/index.html` → `preview.html`)

- **Shell Regions (Logical CSS only — RTL-ready):**
  - Top status/HUD workspace (`padding: var(--space-4) var(--space-5) calc(56px + var(--space-4))`, `overflow-y: auto` so narrow viewports never clip cards).
  - Compact visible governance pill: `Design-Preview · Live-Dateien gesperrt (VETO #9)` using `--color-warning-soft` background and `--color-warning` border/text (`10.59:1` dark / `7.09:1` light).
  - 3-column responsive HUD grid (`repeat(auto-fit, minmax(220px, 1fr))`) for System Mode, Swarm Engine, and Active Jobs / Apps.
  - Quick-Start Chip strip with direct click execution (routes cleanly to Palette / Sequencer / Governance preview):
    - `4x16 Step-Sequencer 909 + 303` (`swarm`)
    - `aether-verify` (`local`)
    - `aether-status` (`local`)
    - `df -h` (`governance`)
  - Bottom fixed taskbar (`height: 48px`, `background: var(--color-surface-elevated)`, `border-block-start: 1px solid var(--color-border)`).
    - Controls: `#start-btn` (`aria-expanded`, `aria-controls="start-menu"`), `#search-btn` (`Strg+Shift+P`), `#theme-toggle` (Dark/Light SVG icon + `aria-pressed`), `#job-badge` (`aria-expanded`, `aria-controls="drawer"`), `#clock` (`tabular-nums`).
- **Command Palette (`#overlay` / `#palette-input`):**
  - Solid tonal overlay (`background: rgba(6, 10, 14, 0.72)` — **no `backdrop-filter: blur`** per `density: 8`).
  - `#palette-input`: `role="combobox"`, `aria-autocomplete="list"`, `aria-expanded`, `aria-controls="match-list"`, `aria-activedescendant`, `maxlength="2000"`.
  - `#match-list`: `role="listbox"`, children `role="option"` with unique `id="match-opt-<idx>"`, `aria-selected="true|false"`, clickable mouse selection, match-type semantic badge (`local` cyan, `governance` amber, `swarm` teal).
  - `#palette-status` and `#match-meta`: `aria-live="polite"`.
  - IME guard: ignore `Enter` / `ArrowUp` / `ArrowDown` when `event.isComposing` is `true` or `event.keyCode === 229`.
- **Overlay Stacking & `Escape` Priority:**
  1. Command Palette (`#overlay`) → returns focus to previous trigger (`state.lastFocus` / `#search-btn`).
  2. Start Menu (`#start-menu`) → returns focus to `#start-btn`.
  3. Jobs Drawer (`#drawer`) → returns focus to `#job-badge`.
  4. Sandboxed App Window (`#app-window`) → clears `srcdoc`/`src="about:blank"` and returns focus to opener or `#search-btn`.
- **Viewport-Clamped Draggable Window:**
  - Clamp `inset-inline-start` / `top` inside `[0, max(0, viewportWidth - rect.width)]` and `[0, max(0, desktopHeight - rect.height)]` so the header can never be dragged off-screen.
  - `#app-frame` background set to `var(--color-surface-sunken)` (eliminates dark-mode white flash).
- **Drop-In Compatibility Invariants (`tests/test_desk.py`):**
  - Required tokens present: `AetherOS`, `Strg+Shift+P`, `/local/desk-session`, `/local/palette`, `/local/swarm`, `job-badge`, `Öffnen`, `closePalette`, `allow-scripts allow-downloads`, `maxlength="2000"`, `document.hidden`, `Aether 909+303`.
  - Forbidden substrings (zero occurrences anywhere, including comments): unsafe DOM HTML setter, `https://`, the 3-letter content-delivery acronym, and same-origin iframe sandbox flag.

## 2. Responsive Breakpoints

| Width | Layout Behavior |
|---|---|
| `375px` | Single-column HUD cards; quick-start chips wrap cleanly with `44px` min-height on touch; taskbar hides verbose shortcut text in `#search-btn` while preserving `Strg+Shift+P` in accessible label; `#drawer` / `#start-menu` / `#app-window` expand full-width within `8px` inline inset. |
| `768px` | 2-column HUD grid; full taskbar visible with compact theme toggle; app window centered with `12px` inset. |
| `1024px` | 3-column HUD grid; app window resizable/draggable with safe clamp. |
| `1440px` | Constrained workspace content (`max-inline-size: 1200px`, `margin-inline: auto`) for comfortable scan length while taskbar spans full viewport. |

## 3. Proposed Waybar GTK3 CSS (`desktop/waybar/style.css` — Non-Destructive Spec)

> [!NOTE]
> Waybar uses **GTK3 CSS**, which does not support `:root` custom properties. Mirror `tokens.css` using `@define-color` declarations. Do **not** apply until VETO `#9` is resolved.

```css
@define-color surface #0b1016;
@define-color surface_elevated #121922;
@define-color surface_overlay #18222e;
@define-color on_surface #e8eff7;
@define-color muted #96a8bc;
@define-color border_subtle #2b3948;
@define-color primary #38bdf8;
@define-color success #4ade80;
@define-color warning #fbbf24;
@define-color danger #f87171;

* {
  border: none;
  border-radius: 0;
  font-family: "JetBrainsMono Nerd Font", "Cascadia Mono", "DejaVu Sans Mono", "Liberation Mono", "Noto Sans Mono", monospace;
  font-size: 13px;
  min-height: 0;
}

window#waybar {
  background: @surface;
  color: @on_surface;
  border-bottom: 1px solid @border_subtle;
}

#workspaces button {
  padding: 0 10px;
  color: @muted;
  border-bottom: 2px solid transparent;
}

#workspaces button.active,
#workspaces button.focused {
  color: @on_surface;
  background: @surface_overlay;
  border-bottom: 2px solid @primary;
}

#workspaces button:hover {
  background: @surface_elevated;
  color: @on_surface;
}

#custom-aether,
#clock,
#cpu,
#memory,
#network,
#battery,
#custom-api {
  margin: 4px 3px;
  padding: 0 10px;
  background: @surface_elevated;
  color: @on_surface;
  border: 1px solid @border_subtle;
  border-radius: 4px;
}

#custom-api.online { color: @success; }
#custom-api.offline { color: @danger; border-color: @danger; }
#battery.warning, #cpu.warning, #memory.warning { color: @warning; border-color: @warning; }
#battery.critical, #cpu.critical, #network.disconnected { color: @danger; border-color: @danger; }
```

## 4. Justitia `#9` Security Notes Reflected in Shell UI

- **`/local/desk-session` (`lib/aether_api_app.py:119,174-182`)**: Without `Host`/`Origin`/`Sec-Fetch-Site` checks, DNS-rebinding or local multi-user requests can leak the session token. UI must visibly surface `Offline / Preview` vs `Connected (live)` vs `Auth Error` — never hide failed session handshakes.
- **Command Palette routing (`lib/aether_palette.py:118,192-214,235,270-295`)**: Because `.exe`/free `shutil.which` currently bypass `looks_like_shell` in v0.13.0, the UI spec treats `local` badges strictly for allowlisted commands only; `governance` commands always display an explicit amber confirmation badge.
- **Swarm Jobs (`agents/meta/meta_agent.py:153-170,210`)**: Pending Judge fix on `image_name` allowlist and line-bound `Exited` check; Jobs Drawer should surface `queued` / `running` / `completed` / `failed` with clear status text (never relying on color alone).
- **URL encoding on app actions**: Future live edit should wrap `app.slug` and `job.id` with `encodeURIComponent(...)` before appending to `/desk/apps/` or `/local/swarm/retry/`.
