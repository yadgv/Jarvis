---
type: moc
tags: [moc, root]
summary: "Top-level scripts in the repo root."
updated: 2026-12-26
---
# Root files MOC

Top-level scripts in the repo root.

- [[autostart]]: Start Hikari when you log in to Windows
- [[config]]: All settings in one place
- [[dictation]]: Hold-a-key dictation: hold DICTATION_KEY, talk, let go, and your words are typed into whatever app you're in
- [[govee]]: Govee Wi-Fi lights (e.g
- [[gui]]: HIKARI corner widget: a small orb of particles that sits on top of your other windows in the top-right corner of the screen
- [[hotkeys]]: Keyboard shortcuts that work from any app (Settings > Look to change them)
- [[install_app]]: Make Hikari an app you can open: a 'Hikari' shortcut on the Desktop and in the Start menu, with the orb as its icon
- [[main]]: HIKARI - Phase 1: wake word -> listen -> think -> speak
- [[theme]]: Hikari's look shared by every window: black, violet glow ramp with a gold accent, HUD lines, mono font (phone CSS copies it)
- [[orb_motion]]: How the corner orb moves around the screen (no Tk here, so it can be tested anywhere)
- [[pointer_overlay]]: Hikari's own pointer: a glowing arrow that glides across the screen to show him things, with a ring around what it points at and a short label
- [[room_context]]: 'Third person in the room' (off by default: ROOM_CONTEXT in config.py)
- [[room_hub]]: The PC side of the room hub (the Jetson Nano speaker, hub/nano_hub.py)
- [[run_tests]]: Ask Hikari a list of real questions and see how he does
- [[settings_window]]: The Settings window: right-click the orb > Settings
- [[startup]]: Startup timing: how long each part takes before Hikari is ready, in the log
- [[talk_tests]]: Hikari talks to Hikari: a second AI plays you, with a goal, and has a real back-and-forth with him
- [[audio_tests]]: Local-only recorded-audio tests (his WAVs, never committed)
- [[quiet]]: quiet(tag, e) for ignored errors (HIKARI_DEBUG=1 prints them)
- [[quick_replies]]: Time/date/hello replies shared by PC and hub (persona/commands.json)
- [[mic_health]]: Runtime dead/deaf mic check (PC + hub)
- [[mishears]]: Commands Whisper gets wrong, put right (PC + hub)
- [[stats_log]]: One line per request for the Stats page (shared by PC and hub)
- [[telegram_bot]]: Talk to Hikari from your phone through a private Telegram bot
- [[train_my_voice]]: Teach the 'Hey Jarvis' wake word your voice, so he ignores other people (and the TV) saying it
- [[try_voices]]: Hear the offline voices (used when there's no internet) and pick one
- [[ui_events]]: A tiny bridge between the voice loop and any window (gui.py)
- [[camera]]: Webcam core for PC and hub (presence, wave, break nudges, room watch, free vision)
- [[camera_kit]]: Camera wave 2: item memory, scans, posture/eye breaks, timeline, timelapse, package watch, gesture shortcuts, codes, colour, privacy timer, health, hand pointer
- [[deals]]: Deal finder core for PC and hub (free DuckDuckGo search, Canadian stores, page prices, best 3)
- [[mind]]: Hikari's mind (linked notes, background tasks, idle thinker, sync)
- [[scheduling]]: Sensible calendar times + travel time from his saved places (PC + hub)
- [[council]]: Council of AIs engine, shared by PC and hub
- [[upgrade_core]]: Self-upgrade signals, council pick, Claude Code task, diff gate (PC + hub)
- [[updater]]: Hikari keeps himself up to date from GitHub releases, and rolls back a bad one
- [[lockin_link]], [[lockin_words]]: the Lock-in app on the PC and its fixed phrases; the hub answers ([[hub-lockin]])
