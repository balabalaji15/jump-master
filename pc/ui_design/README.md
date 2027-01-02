# Skyfall v2.1 — desktop UI prototype

`skyfall_v21.html` is a self-contained (no build step, no external assets) design
prototype for the Skyfall v2.1 desktop assistant. Open it directly in any modern
browser (or present it from the editor). The prototype is interactive and runs
entirely in the page; every number and log line is simulated because the native
desktop shell is not hosted here.

## Design direction

The prototype is a full-screen dark app surface with one persistent shell and a
teal → cyan → mint visual language:

- **Frame** — the app fills the viewport edge to edge with no outer window
  border, radius, shadow or backdrop padding, and no star/Gemini watermark
  anywhere. The title bar rule, floating inspector, palette, toasts and overlays
  are rounded and inset.
- **Sidebar** — a rounded navigation rail that stays visible across every view:
  the orb emblem, **New Chat**, grouped section links and the Upgrade card. It
  collapses to an icon rail below 940px and via its collapse button.
- **Title bar** — `SKYFALL` wordmark, a `v2.1` teal badge and a live
  `● LISTENING` status on the left; a centred rounded search field
  (`⌘K`) in the middle; theme pill, mic, system inspector, settings gear and
  clock on the right.
- **Home stage** — a wide, centred silk-ribbon visualizer canvas (cyan → teal →
  mint) with a soft radial halo and feathered, fully transparent edges. Every
  ribbon drifts in the same direction at the same pace so the motion reads as
  one calm, uniform flow. Below it sit the current request quote with a blinking
  caret and a small `Live • Processing request...` status line.
- **Quick commands** — one rounded pill group holding four segmented actions:
  `Optimize memory`, `UI Inspection`, `Habit Tracker`, `History`.
- **Status cards** — three grounded rounded cards along the bottom:
  `CONVERSATION`, `LIVE EXECUTION` (slightly raised, live resource readout) and
  `HABITS`.
- **Palette** — deep ink/slate surfaces with a teal → cyan → mint glow. No purple
  theme anywhere (the visualizer and accents use the same teal family); light
  theme mirrors the same hues on a pale mist canvas.
- **Type** — system UI sans stack with a monospace face for telemetry, logs and
  clocks.
- **Iconography** — one inline SVG sprite (stroke, `currentColor`) so icons stay
  monochrome in both themes.
- **Density** — the home screen fits an 800×600 viewport with no scrolling; the
  top bar collapses cleanly and the cards stack on narrow widths.
- **Motion** — ribbons drift uniformly at one shared pace; the caret blinks;
  overlays slide and views fade in; all animation honours reduced motion.

## Extended features

The reference home screen stays uncluttered; the remaining v2.1 features live in
overlays and sub-views reached from the title bar, chips, cards and search:

| Area | Where | Notes |
| --- | --- | --- |
| Animated waveform | Home stage | Canvas-rendered ribbons; amplitude follows listening state. |
| Voice / text input + live transcription | Mic button, search field | Mic simulates capture and streams words into the quote; search runs commands or navigates. |
| Smart auto-suggestions | Search palette (`⌘K`) | Matches destinations, commands, history, aliases and habits as you type. |
| Live command execution | Home cards, Inspector, palette | Commands stream into the execution log, update cards and append to history. |
| Real-time UI inspection + diagnostics | Inspector slide-over | Window, focus, element count, anchors, confidence. |
| System resource monitoring | Inspector, `Live Execution` card | Simulated CPU / memory / latency ticks. |
| Persistent privacy indicators | Inspector panel | Gate mode, exfiltration block, 0 items shared, local STT. |
| Habit tracking & prediction | `Habit Tracker` chip, `HABITS` card | Toggleable checklist, streak, today’s progress, next prediction. |
| Conversation history search | `History` chip, `CONVERSATION` card | Search across transcripts from the History view or top-bar palette. |
| Voice command history log | Palette → Voice Command History | Per-command status badges and filtering. |
| Structured explanation mode | Palette → Structured explanation | Step-by-step guide + concept breakdown; presets for VS Code workspace and git rebase, generic template otherwise. |
| Custom voice aliases | Settings | Add / edit / remove (capped at 20), with a safety note. |
| Voice tone settings | Settings | Preset, pitch, speed, warmth sliders. |
| Multi-device sync | Settings → Multi-device sync | Device list with status, sync toggles and “Sync now”. |
| Notification management | Settings → Notifications | Per-item toggles, clear all, delivery rules (push to phone off by default). |
| Theme, motion, density | Title-bar pill, Settings | Dark/light (persisted in `localStorage`), reduce motion, compact density. |

## Settings — integrated shell panels

Settings are integrated directly into the main shell rather than hidden behind
a separate page: the sidebar is always present beside the Home view and switches
the main panel in place. The gear in the title bar (or palette → Settings, or the
`open settings` command) jumps to the Settings view; selecting any sidebar
section from Home swaps the content area to that panel and highlights the active
item. The panel has a routing pill, Configuration and Export actions, a hero
visualizer, suggestion chips, anticipation bar, composer and three feature
cards. Everything from the earlier Settings view stays reachable here, alongside
the master-prompt feature areas:

| Sidebar section | Contains |
| --- | --- |
| Home | Full-screen main interface with the ribbon visualizer, request quote, quick commands and status cards. |
| Overview | Hero visualizer (the same uniform ribbon canvas), Arise Capture / Brainstorm / Make a Plan chips, intent anticipation bar, prompt composer (Attach / Settings / Options / mic / send), three feature cards. |
| Voice & Audio | Audio state + AEC equaliser, mic gain, AEC / push-to-talk / mute toggles, contextual handoff (Edge NPU / Hybrid / Cloud Offload + Strict Local Mode), live transcription, Voice tone, Custom voice aliases, voice command status. |
| Appearance | Dark/Light segmented control, reduce motion, compact density, subtle 3D depth, adaptive interface modes + Lock Layout, quick shortcuts. |
| Privacy & Security | Safety guard toggles, Privacy Shield preview with temporary unmask and re-scan, least-privilege permissions dashboard, safety-gate preview, semantic verification badges. |
| Notifications | Notification list (synced with the original view), delivery rules including push-to-phone (off by default), digest pill, focus timeline and Release digest. |
| Integrations | MCP Integration Hub with per-server capability badges, negotiation status, visual-fallback confirmation, encrypted multi-device sync (shared with the original view). |
| Live Execution | Master Control Upgrade toggle, checkpoint recovery banner, pipeline tracker with Pause / Step Back / Cancel, self-correcting fix card, live system resources + Boost Active App, real-time UI inspection, execution log. |
| Habits & Routines | Streak / today / prediction stats, today’s habits (shared state) and suggested routines to Enable or Discard. |
| Memory & Arise | Arise encrypted screen snapshots, memory search and forget, recalled context chips, proactive-intelligence toggles and reset of dismissed suggestions. |
| History & Commands | Conversation history search, voice command log filter, smart / proactive suggestion toggles (shared state with the original views). |
| Shortcuts & Macros | Mouse gesture studio (draw L / C / ↑ with radial preview), custom voice shortcuts, drag-and-drop dock, dynamic widgets. |
| Learn & Explain | Structured explanation form, step-by-step guide, concept breakdown and verification badge legend (shared state). |

The sidebar collapses to an icon rail below 940px (and via its collapse button);
all lists render into both the original sub-views and the Settings panels so
state stays in sync. Export downloads `skyfall-v2.1-settings.json` from the page.

## Keyboard

- `Ctrl/⌘ + K` — focus the search palette.
- `↑` / `↓` — move through suggestions; `Enter` runs the selected item.
- `Esc` — close the palette or the inspector.

## Status

This is the visual/UX prototype only. Porting it to the WPF desktop app
(`pc/features/*.cs`) still needs a machine with the .NET toolchain so the
desktop can be rebuilt and packaged.
