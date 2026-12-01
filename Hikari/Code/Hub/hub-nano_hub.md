---
type: code
area: hub
path: hub/nano_hub.py
summary: "Hikari room hub: runs on the Jetson Nano (or a Pi) with a USB speakerphone"
aliases: [nano_hub.py]
tags: [code, hub]
updated: 2026-12-01
---
# hub/nano_hub.py

Hikari room hub: runs on the Jetson Nano (or a Pi) with a USB speakerphone.

## Docstring (more)
1. Listens for "Hikari" or "Nour" said on its own (short word, checked by Whisper) or "Hey Jarvis" (openWakeWord).
     A short phrase (up to 4 s, between pauses) that starts or ends with his name is run straight away:
     "good morning, Hikari" runs the good morning routine. He answers his name with just "Sir?" / "Yes, sir?".
  2. Records what you say and turns it into text (Groq's free Whisper; the
     small local Whisper when the internet is down, if it's installed).
  3. Answers:
       PC Hikari is on   -> the PC answers (all its tools, memory and music)
       PC is off         -> the free cloud brains (keys copied from the PC when they paired; never Claude)
       no internet       -> fixed commands only (time, date, timers, the Govee light)
     "Lights on/off", "dim the light to 30", "make the light blue" are always done right
     here (govee.py), with no brain, whether the PC is on or not.
  4. Speaks the reply (Fish Audio, the same Hikari voice; espeak-ng if that fails; after a key/credits
     error from Fish, espeak-ng for 30 min).

Kept to Python 3.8 (Ubuntu 18.04 on the Nano). Settings: ~/.jarvis-hub/hub.json
and these environment variables (all optional):
  HUB_MIC, HUB_SPEAKER   ALSA devices, e.g. plughw:CARD=EMEET  (default: the first EMEET/USB card)
  HUB_PC                 the PC's address, if finding it on the network doesn't work
  HUB_WAKE_THRESHOLD     0.5 (lower = wakes more easily)

## Public names
- `log`
- `load_state`
- `save_state`
- `fish_settings`
- `PC` (class)
- `duration`
- `fixed_command`
- `prayer_times`
- `prayer_answer`
- `config_calendar_urls`
- `icloud_events`
- `calendar_note`
- `email_note`
- `env_keys`
- `split_commands`
- `which_macro`
- `FreeBrain` (class)
- `online`
- `find_card`
- `pulse_devices`
- `devices`
- `Mic` (class)
- `loudness`
- `record`
- `to_wav`

## Lines
1267

Part of [[Room hub]]
