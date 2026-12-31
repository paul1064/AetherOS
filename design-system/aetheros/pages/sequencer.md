# Page Override: Aether 909+303 Sandboxed Step-Sequencer

> [!NOTE]
> **Status:** Live ausgerollt in `desktop/desk/sequencer.html` (nach Judge-Freigabe in `#16`), inkl. eigenem Theme-Toggle für Standalone-Aufrufe, `postMessage`-Sync vom Host, 4×4-Taktgruppierung, In-Place-DOM-Updates, `masterGain <= 0.12`, JSON-Export und kompakter Fensterpassung (`#app-window` `490px`).

Inherits all global tokens, typography, motion, and accessibility invariants from [`../MASTER.md`](../MASTER.md).

## 1. Sandbox & Isolation Contract

- **Host mounting:** Always rendered inside `<iframe id="app-frame" sandbox="allow-scripts allow-downloads" title="Aether 909+303 Step-Sequencer">` — **never** grant `allow-same-origin`.
- **Network isolation:** Zero external fetches, zero web fonts, zero outbound audio assets. Production served under `APP_CSP` (`default-src 'none'; connect-src 'none'`).
- **Theme sync across opaque origin:** Parent shell posts `{ type: "aether-theme", theme: "dark" | "light" }` via `postMessage`. The iframe validates `event.data && event.data.type === "aether-theme"` and applies only `"dark"` or `"light"` to `document.documentElement.dataset.theme` (rejects everything else; never touches parent DOM or storage).
- **Preview implementation (`preview.html`):** Mounts via `frame.srcdoc` built from static string template with zero untrusted user input and zero unsafe DOM HTML string setters.

## 2. Layout & Tactile Ergonomics

- **Header bar:** Track summary (`Aether 909+303`), live step readout (`01 / 16`, `tabular-nums`), and BPM badge.
- **Transport toolbar:**
  - `Play` / `Stop` toggle buttons with inline SVG icons (`viewBox="0 0 24 24"`, `aria-hidden="true"`).
  - `Clear` button (danger-soft hover, resets pattern safely).
  - Preset buttons: `Tekno 909`, `Acid 303`, `Break` — instant non-destructive pattern switching.
  - BPM slider (`<input type="range" min="90" max="165" value="132">`) with explicit `<label>` and monospace value output (`132 BPM`).
- **4×16 Beat Matrix (4×4 Bar Grouping):**
  - Tracks: `Kick` (`--color-primary`), `Hat` (`--color-warning`), `303 A` (`--color-success`), `303 B` (`--color-accent-teal`).
  - Each row begins with a Track Label + clickable Mute toggle (`aria-pressed="true|false"`, `aria-label="Kick stummschalten"`).
  - 16 steps arranged inside 4 visual bar groups (`gap: 10px` between bars, `gap: 4px` inside a bar) with numbered column ticks (`1`..`16`, bold accent on `1`, `5`, `9`, `13`).
  - Horizontal scroll wrapper (`overflow-x: auto; padding-block-end: 4px`) prevents clipping at `375px` while keeping crisp 4×16 geometry at `>= 768px`.
  - Step buttons: `min-width: 32px; min-height: 36px` desktop, expanding to `min-width: 44px; min-height: 44px` under `@media (pointer: coarse)`.
  - Every step button exposes:
    - `aria-label="<Track> Step <1-16> (<Bar>.<Beat>)"`
    - `aria-pressed="true|false"`
    - Visible `:focus-visible` ring (`2px solid var(--color-focus-ring)`).
    - Active step indicator (`box-shadow: inset 0 0 0 2px var(--color-on-surface)` on current playhead column — distinct from selection fill so color-blind users read both active and playhead state clearly).

## 3. Performance & Focus Preservation Invariant

- **No DOM teardown per tick:** The legacy `sequencer.html` called `grid.replaceChildren()` on every 140ms beat tick, destroying keyboard focus and forcing 64 button allocations ~7×/sec.
- **Required pattern:** Construct all 64 `<button>` elements **once** during initialization, store references in a 2D array `stepButtons[track][step]`, and update only `.classList` and `aria-pressed` on toggle or playhead advance.

## 4. Speaker-Safe WebAudio Synthesis

- Single lazy-initialized `AudioContext` created on explicit user gesture (`Play` click).
- **Master safety bus:** `masterGain.gain.value = 0.12` (hard ceiling `<= 0.12`, prevents clipping even when all 4 tracks trigger simultaneously!).
- **Click-free envelopes:** Every triggered voice ramps cleanly (`linearRampToValueAtTime` attack `0.004s`, `exponentialRampToValueAtTime` release to `0.0001`).
- **Tempo timing:** `stepMs = Math.round((60000 / bpm) / 4)` (16th notes). Changing BPM reschedules interval seamlessly if playing.
- **Visibility safety:** Pause audio clock / mute voice trigger when `document.hidden` becomes `true`, stopping runaway tabs gracefully.
