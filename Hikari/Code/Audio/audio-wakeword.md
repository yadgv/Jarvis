---
type: code
area: audio
path: audio/wakeword.py
summary: "Listens for 'Hey Hikari' using openWakeWord (free, runs on the Pi), and for just 'Hikari' (WAKE_ON_NAME) with a two-step check: a short word said on i"
aliases: [wakeword.py]
tags: [code, audio]
updated: 2026-12-08
---
# audio/wakeword.py

Listens for "Hey Hikari" using openWakeWord (free, runs on the Pi), and for just "Hikari" (WAKE_ON_NAME) with a two-step check: a short word said on its own, with a pause before and after, is transcribed locally and wakes him only if it was his name. Ordinary talking never gets transcribed.

Dec 8: a name needs two readings to agree: with the name hint, then without it (`sounds_like_his_name`, everyday words like 'no'/'now' refused). `last_wake` = 'name' or 'model'; [[main]] judges the first sentence after a bare-name wake (brain `NAME_WAKE_NOTE`, may answer `[ignore]`) and stays quiet if nothing was heard.

## Public names
- `custom_models`
- `model_language`
- `take_room_audio`
- `is_name`
- `sounds_like_his_name`
- `last_wake`
- `name_language`
- `NameSpotter` (class)
- `wait_for_wake_word`
- `watch_for_interrupt`

## Uses
`audio.recorder`, `audio.stt`, `brain`

## Lines
275

Part of [[Audio MOC]]
Dec 3: feeds every chunk to [[mic_health]]; a minute of pure zeros returns `("mic_dead", None)` so [[main]] can switch mics.
