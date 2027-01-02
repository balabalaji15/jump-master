# Skyfall v2.1 — desktop UI prototype

`skyfall_v21.html` is a self-contained (no build step, no external assets) design
prototype for the Skyfall v2.1 desktop assistant. Open it directly in any modern
browser (or present it from the editor). The prototype is interactive and runs
entirely in the page; every number and log line is simulated because the native
desktop shell is not hosted here.

## Design direction

The reference is a single dark glass window floating on a slate backdrop:

- **Frame** — a large rounded-rectangle window inset on a soft slate gradient,
  with a thin 1px border and a deep shadow, plus a small four-point star
  watermark at the bottom-right of the backdrop.
- **Title bar** — `SKYFALL` wordmark, a `v2.1` teal badge and a live
  `● LISTENING` status on the left; a centred rounded search field
  (`⌘K`) in the middle; theme pill, mic, battery/status and clock on the right.
- **Home stage** — a centred, symmetrical flowing silk-ribbon waveform
  (cyan → teal → mint) with a soft radial halo, the current request quote with a
  blinking caret, and a small `Live • Processing request...` status line.
- **Quick commands** — one rounded pill group holding four segmented actions:
  `Optimize memory`, `UI Inspection`, `Habit Tracker`, `History`.
- **Status cards** — three grounded rounded cards along the bottom:
  `CONVERSATION`, `LIVE EXECUTION` (slightly raised, live resource readout) and
  `HABITS`. There is no sidebar.
- **Palette** — deep ink/slate surfaces with a teal → cyan → mint glow. No purple
  anywhere; light theme mirrors the same hues on a pale mist canvas.
- **Type** — system UI sans stack with a monospace face for telemetry, logs and
  clocks.
- **Iconography** — one inline SVG sprite (stroke, `currentColor`) so icons stay
  monochrome in both themes.
- **Density** — the home screen fits an 800×600 viewport with no scrolling; the
  top bar collapses cleanly and the cards stack on narrow widths.
- **Motion** — ribbons drift continuously; the caret blinks; overlays slide and
  views fade in; all animation honours reduced motion.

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

## Keyboard

- `Ctrl/⌘ + K` — focus the search palette.
- `↑` / `↓` — move through suggestions; `Enter` runs the selected item.
- `Esc` — close the palette or the inspector.

## Status

This is the visual/UX prototype only. Porting it to the WPF desktop app
(`pc/features/*.cs`) still needs a machine with the .NET toolchain so the
desktop can be rebuilt and packaged.
