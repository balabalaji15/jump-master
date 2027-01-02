Skyfall 0.5.48 for Windows 11 x64

This release rebuilds the native WPF window into the **Skyfall v2.1 obsidian-teal desktop shell** (top titlebar, persistent left sidebar rail, centered search pill, Upgrade card), adds the **Arise particle convergence overlay** (silent, concluding with "Arise completed."), upgrades **Upgrade** with a **dock-origin liquid-flow outline animation + chime sound**, and fixes **Bluetooth / Home-Theater speaker echo loops** with strict half-duplex playback mic gating.

## What is new in 0.5.48

- **Skyfall v2.1 desktop shell (`Main.xaml`, `SidebarNav.cs`)**: `1080x680` obsidian-teal window with 64px-style titlebar (`SKYFALL v2.1`, centered command search), persistent `212px` left sidebar rail (`New chat`, `Features`, `Workspaces`, bottom `Upgrade` card), and smooth feathered cyan-teal-mint wave backdrop.
- **Arise particle convergence overlay (`UpgradeOverlay.cs`, `arise.py`)**: 28 cyan-teal particles converge across the screen with zero mid-action chatter, ending with `"Arise completed."`.
- **Ben 10 Upgrade liquid outline & chime (`UpgradeOverlay.cs`, `upgrade_mode.py`)**: Two-tone chime (`ding-ding`) + liquid origin pulse expanding from the dock edge into a live per-window marching cyan-teal outline, plus deep MCP/CLI/codebase guidance.
- **Bluetooth / Home-Theater echo-loop fix (`src/freefall/live/agent.py`)**: Strict half-duplex playback mic gating in speaker mode (`not self.duplex`) stops outgoing mic audio while the agent's own voice plays (plus 2.0 s BT latency/reverb tail), eliminating repeated feedback loops.

## Earlier in 0.5.47

This release adds **per-window Upgrade tracking**, an **Arise notes & history viewer**, a **Quick command palette**, and **autonomous self-healing & predictive resource planning** on top of the exact obsidian-teal `0.5.46` UI.

## What is new in 0.5.47

- **Per-window Upgrade tracking (`UpgradeOverlay.cs`)**: The animated Ben 10 Upgrade–inspired cyan-teal outline now tracks the active foreground window bounds live.
- **Arise notes & history viewer (`AriseViewer.cs`)**: Searchable window for plain JSONL Arise screen snapshots.
- **Quick command palette (`QuickPalette.cs`)**: Fast launcher for Arise, Upgrade, dynamic widgets, notes, and Settings.
- **Autonomous self-healing & predictive resources (`self_heal.py`)**: Deterministic recovery playbooks (`stale_target`, `timeout`, `popup_block`, `network_drop`) and workload-based concurrency/cache planning.

## Earlier in 0.5.46

This release refines the native WPF UI to precisely match the **obsidian-teal Skyfall v2.1** screenshots — zero purple/violet tint anywhere, deeper obsidian-teal surfaces, luminous cyan → teal → mint layered silk-ribbon wave visualizer, and a smoothly feathered radial backdrop halo.

## What is new in 0.5.46

- **Exact obsidian-teal palette**: `#050C0E` ground, `#0A1417` raised surfaces, `#182A2F` hairlines, `#2CE0C3` glowing cyan-teal accent (dark) and `#F2F8F8` ground / `#0C7C6D` deep teal (light). Zero purple or violet tint.
- **Layered luminous ribbon wave visualizer**: Three intersecting cyan → teal → mint silk-ribbon waves over a soft radial teal halo, feathered to transparent on every edge.
- **Feathered obsidian-teal backdrop**: Smooth multi-stop radial ambient glow fading cleanly to transparent with no sharp top, bottom, or side cuts.

## Earlier in 0.5.45

This release completes the Skyfall improvements checklist on top of the **Teal v2.1** native WPF UI (`0.5.44`) and enlarged Custom instructions (`0.5.43`).

## What is new in 0.5.45

- **Arise command (`arise.py`)**: Say "Arise" to save a redacted, DPAPI-encrypted snapshot of active screen context into local memory with searchable recall.
- **Upgrade command & overlay state (`upgrade_mode.py`)**: Say "Upgrade" to enter retained-context master workflow mode and emit `upgrade_overlay` state around the target app (respecting all safety approvals).
- **Mouse gestures (`mouse_gestures.py`)**: Pointer stroke recognizer (`left`, `right`, `up`, `down`, `L`, `Z`) mapped to customizable desktop actions.
- **Dynamic widgets (`dynamic_widgets.py`)**: Validated JSON widget spec builder (`metric`, `checklist`, `progress`, `table`, `alert`).
- **Focus-aware notifications (`notifications.py`)**: Priority filtering across `normal`, `focus`, `deep_work`, and `meeting` modes.
- **Global event awareness (`event_calendar.py`)**, **proactive security scan (`security_scan.py`)**, **pipeline task decomposition & capability negotiation (`pipeline_planner.py`)**, and **autonomous semantic verification (`semantic_verify.py`)**.

## Earlier in 0.5.44

This release brings the **Skyfall v2.1 futuristic teal** native desktop UI to Windows WPF, with a smoothly feathered radial backdrop, an integrated silk-ribbon wave visualizer, softer rounded geometry, and no purple theme anywhere. All enlarged Custom instructions (`32,000` / `36,000` caps) and Phase 1–4 features remain included.

## What is new in 0.5.44

- **Teal v2.1 native palette**: Deep ink-slate dark theme (`#070D10` ground, `#0E161A` raised surfaces, `#36DFC2` glowing teal Signal) and pale mist-teal light theme (`#F4F9F9` ground, `#0C7C6D` deep-teal Signal), passing WCAG 4.5:1 text contrast.
- **Smoothly feathered backdrop**: Soft multi-stop radial backdrop gradient fading cleanly to transparent on every edge with no sharp top, bottom, or side cuts.
- **Integrated ribbon wave visualizer**: Subtle dual silk-ribbon curves on the main stage feathered to transparent at both ends.
- **Softer modern controls**: `RadiusControl` 10, `RadiusSurface` 14, `RadiusCheck` 5.

## Earlier in 0.5.43

This release introduces a redesigned **Cosmic Violet** UI theme inspired by a modern obsidian-violet glass desktop assistant: deeper obsidian-violet surfaces, luminous electric-violet Live/active accent, softer rounded controls and input surfaces, an orb-framed Skyfall header mark, and a subtle ambient radial glow — all while maintaining WCAG 4.5:1 text contrast in both dark and light palettes.

## What is new in 0.5.43

- **Cosmic Violet palette**: Deep obsidian-violet dark theme (`#0E0A14` ground, `#191224` raised surfaces, `#B07CFF` electric-violet Signal) and matching soft mist-violet light theme (`#F6F3FA` ground, `#6D28D9` royal-violet Signal).
- **Softer modern geometry**: Refined rounded corners (`RadiusControl` 8, `RadiusSurface` 14, `RadiusCheck` 5) and deeper companion elevation shadow.
- **Expanded custom instructions**: Enlarged the Custom instructions editor (`InstructionsHeight` 220 with vertical scrolling and no tight UI `MaxLength` cap) and raised worker/brain memory caps to 32,000 / 36,000 characters so you can add detailed prompts.
- **Ambient glow & orb emblem**: Subtle radial glow behind the main window and a circular orb-framed Skyfall emblem in the header.

## Earlier in 0.5.42

This release integrates master prompt v2.1 into the core app logic: action-first autonomous orchestration, CPU and latency telemetry with critical voice-only alerts, speech-to-text spelling correction, habit learning with next-command prediction and a bounded smart cache, structured JSON/graph voice macros, a modular plugin framework, dynamic prompt refinement, and stronger credential-exfiltration blocking on top of Skyfall 0.5.41.

## What is new in 0.5.42

- **CPU and latency telemetry**: The resource guard now samples CPU percent and records tool/model call latencies, reports p95/avg/max, trims memory and clears caches on high load, and emits a brief voice-only critical alert (once per distinct alert) when memory, CPU, disk or process use goes critical.
- **Speech spelling correction**: Dictation fixes common spoken splits and homophones for app and developer terms ("sky fall" -> Skyfall, "git hub" -> GitHub, "v s s code" -> VS Code) while leaving Tanglish and ordinary prose untouched.
- **Structured voice macros**: Custom voice commands (Settings) can be plain actions or structured JSON/graph macros with steps, conditions and a chained `next` trigger (cycle-safe), all guidance only.
- **Habit learning and next-command prediction**: Learned locally from accepted typed words and commands, with bounded next-command suggestions exposed as memory lines and through `bridge.py --query habit_predict`. Guidance only — never approves or skips anything.
- **Smart cache**: A bounded TTL cache for hot local lookups, cleared on self-heal, used for habit and other fast lookups.
- **Modular plugin framework**: Features are self-contained modules under `pc/freefall_pc/features`, loaded in sorted name order, each declaring the request fields and hooks it owns; introspected through `bridge.py --query plugin_list`.
- **Dynamic prompt refinement**: Rewrites the task into an action-first form for model providers (memory text only), keeping the person's words in charge.
- **Stronger exfiltration blocking**: The safety gate denies commands that appear to upload local credentials, private keys, or `.env` files to a remote host; loopback targets and ordinary downloads are unaffected.
- **Bundled Python 3.14.11** and **October 2030** support.

## What is new in 0.5.41

- **Delegation to coding agents**: Complex app, software, research and debugging tasks can be handed to an installed coding agent (OpenCode, Codex or Aider) on this PC. Simple and quick tasks stay direct, and a delegated task carries no saved keys, app contents, screen, display or extra request fields.
- **Live delegation overlay**: A compact always-on-top HUD shows the active task's current state while a delegated agent works: `THINKING`, `SEARCHING`, `DELEGATING`, `WORKING`, `VERIFYING` with retry counts, `DONE` with a short summary, or `ERROR`. It minimizes to a small status pill a few seconds after completion, with controls to stop the task, expand the log, or keep it open.
- **Background task monitor**: A separate window lists delegated tasks and their live output, so long runs can be watched without blocking the main window.
- **OpenCode working procedure**: Planner and Live replies follow a shared working procedure: inspect the request and context, make a short plan for multi-step work, use available tools, verify the result, and report only what is confirmed.

## What is new in 0.5.40

- **Voice profile**: In Settings, then Voice profile, choose the voice used for replies read aloud and set pitch and speed. Skyfall keeps one voice for the session unless you save a different one.
- **Noise cancellation for speech recognition**: Turn on noise cancellation to filter steady background noise from Windows dictation, offline dictation and Live voice. It is on by default.
- **Checked actions and visual self-correction**: The planner validates commands, text and screen actions before acting, confirms the target window, focused field and cursor first, runs sequential steps in order, and inspects the screen afterwards to self-correct.
- **Clearer replies and status words**: Replies stay brief, use your language, never echo you, and keep full task context. Internal statuses are spoken in plain words, and confirmed states use the exact wording `Done`, `Command executed` and `Access granted`.
- **System health and self-healing**: Settings, then System health shows memory, disk and integration health. Automatic checks run every two minutes and on demand. During work Skyfall monitors memory, disk, process use and model request failures, trims unused memory, clears caches and removes only stale Skyfall temporary files.
- **Plainer API error handling**: Model request failures are classified as key, access, credit, model or connection problems with a plain next step instead of a raw error.

## What is new in 0.5.39

- **Built-in fact checking**: A bundled Obscura headless browser checks facts against public web results and Wikipedia, so Skyfall can verify information before answering and avoid mistakes.
- **Settings, then Fact checking**: Turn the feature on or off, check that the browser is ready, and type a fact or question to check by hand. Questions leave this PC only when you press the button or Live voice asks.
- **Live voice tool**: In Live voice, Skyfall can call `obscura_verify` to look up a date, number, name, version, or quote before it answers. It returns short evidence with source links and sends nothing from your screen.
- **Safer web access**: Only public http and https addresses are allowed. Local, private, link-local, and unsafe mapped addresses are refused, and queries never use stealth or private-network access.

## What is new in 0.5.38

- **Encrypted local memory at rest**: Local memory sections, daily conversation logs, and daily activity logs are sealed with Windows DPAPI (`skyfall-dpapi:v1:`) for your Windows account, with transparent compatibility for existing plaintext files.
- **Custom emergency stop voice phrase**: Set a personal emergency stop phrase in Settings (for example, "red alert") to halt Skyfall immediately in Live voice or hands-free mode, alongside Esc twice.
- **Live status overlay**: The dashboard and companion display real-time phase (`Idle`, `Thinking`, `Working`) and network availability status.
- **Local time and region awareness**: Model tasks receive your local date, time, time zone, UTC offset, and region automatically (toggleable in Settings, never sent to the offline demo or local commands).
- **Correction memory & daily activity log**: Mid-task corrections are remembered locally to avoid repeating past mistakes, and tasks are logged chronologically in encrypted daily files.
- **User profile & custom voice commands**: Save your name, role, preferences, and up to 20 custom voice aliases in Settings.
- **Dynamic tone matching, session continuity, visual verification & recovery**: Guides live voice and planner to match user tone with empathy, retain task context across app switches until explicitly closed, verify the screen before responding, and recover cleanly from unexpected pop-ups or lag.
- **Download integrity, resource awareness & safe skill guidance**: SHA-256 verification helper for downloaded software, lightweight CPU/desk responsiveness query, and safe clarification guidance for unfamiliar requests.

## Make it sound like you

Open Settings, then Reply style. Choose a preset (Friendly, Warm and direct, Concise, Formal or Playful), a reply length, a voice reply tone (Friendly, Calm, Lively or Professional), optional light humor, and up to 240 characters of your own style words. Your choices shape both spoken replies in Live voice and written replies. They guide wording only: they never approve a step, skip a confirmation, change the mode or widen what is shared.

## Talking skills

In Settings, then Talking skills, turn on the conversation habits you want: ask one short question when a request is unclear, outline a multi-step plan, say what will happen before a step that cannot be undone, recap when a task ends, or name the next step in Guide mode.

## OpenAI reply options

In Settings, then OpenAI reply options, choose reasoning effort and reply detail (Low, Medium or High). They apply only when the OpenAI model service is chosen and are sent as reasoning.effort and text.verbosity. Higher reasoning takes more time and care; higher detail gives longer replies.

## A startup guide that stays out of the way

A single next-step line appears on the home screen for a new owner and in Settings, then disappears once setup is done. It is not a tour and never covers other controls. Hide it at any time.

## Animation style

Choose Standard, Gentle, Quick or None in Settings. Every style eases out, never bounces, lasts at most 200 ms, and is instant when Windows animation effects are off.

## Live voice, clearer than before

Live now drops the agent's own voice heard back through the speakers as user speech, so it does not answer itself. Short barge-ins like stop, wait, no and yes still reach the model. Say "Skyfall" before each request in hands-free listening.

## The rest stays the same

Skyfall asks before it sends, pays, books, signs, deletes or publishes. Esc twice stops everything. What you hide stays hidden, and you see what was sent before a task runs.

## Download

**Skyfall-Setup-x64.msi** installs it. **Skyfall-Portable-x64.zip** runs without installing.

First time? If Windows shows a blue box, choose More info, then Run anyway. We are not signed yet, so do this only for a file from our own page. To be sure, compare it with **SHA256SUMS.txt**. Python 3.14.11 is built in, with updates until October 2030.
