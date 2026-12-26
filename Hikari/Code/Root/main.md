---
type: code
area: root
path: main.py
summary: "HIKARI - Phase 1: wake word -> listen -> think -> speak"
aliases: [main.py]
tags: [code, root]
updated: 2026-12-26
---
# main.py

HIKARI - Phase 1: wake word -> listen -> think -> speak.

## Public names
- `followup_options`
- `is_acknowledgement`
- `is_closer`
- `sign_off`
- `conversation_seconds`
- `followup_action`
- `strip_name`
- `is_just_name`
- `normalize`
- `is_exit`
- `pending_task_result`
- `respond`
- `heard_part`
- `say`
- `wait_for_trigger`
- `main`

## Uses
`audio`, `audio.recorder`, `audio.stt`, `audio.tts`, `audio.wakeword`, `brain`, `brain.llm`, `skills`

## Tests
`tests/test_main.py`

## Lines
613

Part of [[PC Hikari]]
Dec 3: marks `usage.mark('speech_end'/'stt'/'first_audio')` around each voice turn for the Stats page stage timings.
Dec 3: `mic_problem(kind, stream)` for [[mic_health]]: check_mic, reopen the stream on a new device, speak once an hour.

Dec 7: on a voice wake, calls `room_hub.claim_wake()` so the room hub doesn't answer too.
Dec 8: starts `self_upgrade.start()` (hourly "doing badly?" check).

- Dec 16: a "dead" mic (a minute of silence) always reopens a fresh stream, even if a test recording hears the mic. Dec 15 log: restarting the old stream left it silent and it went "dead" thousands of times.
Dec 26: Lock-in app phrases go through [[lockin_link]].
