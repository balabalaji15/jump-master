# Skyfall v2.1 — desktop UI prototype

`skyfall_v21.html` is a self-contained (no build step, no external assets) design
prototype for the futuristic, minimalist Skyfall v2.1 desktop assistant.

Open it directly in any modern browser (or present it from the editor). The
prototype is interactive and runs entirely in the page; every number and log
line is simulated because the native desktop shell is not hosted here.

## Design direction

- **Palette** — deep ink/slate surfaces with a teal → cyan → mint glow. No purple
  anywhere; light theme uses the same hues on a pale mist canvas.
- **Type** — geometric sans stack (`Sora` / `Space Grotesk` / system) with a
  monospace face for telemetry and logs.
- **Iconography** — one inline SVG sprite (stroke, `currentColor`) so icons stay
  monochrome in both themes.
- **Depth** — subtle pointer-driven 3D tilt and a spotlight sheen on cards, soft
  waveform glow, no heavy shadows.
- **Density** — the home screen fits a 800×600 viewport with no scrolling; the
  sidebar collapses to an icon rail below 900px.

## What is in the prototype

| Area | Where | Notes |
| --- | --- | --- |
| Animated waveform | Home | Canvas rendering; amplitude follows listening state. |
| Voice / text input + live transcription | Input dock | Mic button simulates capture and streams words into the quote. |
| Smart auto-suggestions | Input dock | Case-insensitive suggestions from commands, habits, aliases, history. |
| Live command execution | Home card, Inspector, `⌘K` | Commands append to history and stream log lines. |
| Real-time UI inspection + diagnostics | Inspector slide-over | Window, focus, element count, anchors, confidence. |
| System resource monitoring | Inspector, Live Execution card | Simulated CPU/RAM/disk/latency ticks. |
| Persistent privacy indicators | Sidebar + dock privacy line + Inspector | On-device STT, read-only screen, exfiltration guard, 0 items shared. |
| Habit tracking & prediction | Habits view, Home card | Toggleable checklist, streak, next predicted command. |
| Conversation history search | History view, top-bar search | Filters transcripts and commands; global search across all data. |
| Voice command history log | Commands view | Per-command status badges. |
| Structured explanation mode | Explain view | Step-by-step guide + concept breakdown panes; presets for VS Code workspace and git rebase, generic template otherwise. |
| Custom voice aliases | Settings | Add / edit / remove (capped at 20), with a safety note. |
| Voice tone settings | Settings, dock chip | Preset, pitch, speed, warmth. |
| Multi-device sync | Devices view, top-bar pill | Device list with status and "Sync now". |
| Notification management | Notifications view, bell button | Per-item toggles, clear all, delivery rules. |
| Theme, motion, density | Top bar, Settings | Dark/light (persisted in `localStorage`), reduce motion, compact density. |
| Proactive suggestions | Home | Dismissable "Suggested: …" strip. |

## Status

This is the visual/UX prototype only. Porting it to the WPF desktop app
(`pc/features/*.cs`) still needs a machine with the .NET toolchain so the
desktop can be rebuilt and packaged.
