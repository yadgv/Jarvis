---
type: code
area: audio
path: audio/wakeword.py
summary: "Listens for 'Hey Hikari' using openWakeWord (free, runs on the Pi), and for just 'Hikari' (WAKE_ON_NAME) with a two-step check: a short word said on i"
aliases: [wakeword.py]
tags: [code, audio]
updated: 2026-12-01
---
# audio/wakeword.py

Listens for "Hey Hikari" using openWakeWord (free, runs on the Pi), and for just "Hikari" (WAKE_ON_NAME) with a two-step check: a short word said on its own, with a pause before and after, is transcribed locally and wakes him only if it was his name. Ordinary talking never gets transcribed.

## Public names
- `custom_models`
- `model_language`
- `take_room_audio`
- `is_name`
- `name_language`
- `NameSpotter` (class)
- `wait_for_wake_word`
- `watch_for_interrupt`

## Uses
`audio.recorder`, `audio.stt`, `brain`

## Lines
275

Part of [[Audio MOC]]
