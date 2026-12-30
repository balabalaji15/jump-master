Skyfall 0.5.38 for Windows 11 x64

This release adds Phase 1 safety, privacy, status, and context upgrades on top of Skyfall 0.5.37.

## What is new in 0.5.38

- **Encrypted local memory at rest**: Local memory sections and daily conversation logs are sealed with Windows DPAPI for your Windows account (`skyfall-dpapi:v1:`), with transparent compatibility for existing plaintext files.
- **Custom emergency stop voice phrase**: Set a personal emergency stop phrase in Settings (for example, "red alert") to halt Skyfall immediately in Live voice or hands-free mode, alongside Esc twice.
- **Live status overlay**: The dashboard and companion now display real-time phase (`Idle`, `Thinking`, `Working`) and network availability status.
- **Local time and region awareness**: Model tasks now receive your local date, time, time zone, UTC offset, and region automatically (toggleable in Settings, never sent to the offline demo or local commands).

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
