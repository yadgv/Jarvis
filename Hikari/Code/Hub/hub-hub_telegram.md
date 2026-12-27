---
type: code
area: hub
path: hub/hub_telegram.py
summary: "Text Hikari on Telegram while the PC is off: the room hub answers instead"
aliases: [hub_telegram.py]
tags: [code, hub]
updated: 2026-12-27
---
# hub/hub_telegram.py

Text Hikari on Telegram while the PC is off: the room hub answers instead.

## Docstring (more)
Uses the same bot as the PC (TELEGRAM_BOT_TOKEN and TELEGRAM_ALLOWED_IDS, from keys.env or pairing).
While PC Hikari is up, the PC's bot answers and the hub stays quiet. Telegram lets only one
reader at a time, so if the hub gets "Conflict" it backs off and leaves it to the PC.
Text and voice notes (heard with Groq Whisper). Runs on Python 3.8 (the Nano).

## Public names
- `allowed_ids`
- `call`
- `send`
- `voice_text`
- `handle`
- `loop`

## Lines
101

Part of [[Room hub]]

On 409 Conflict the hub backs off 2, 4, 8 ... up to 60 minutes (each try knocks the PC's reader off once), resetting after a clean poll.
Dec 26: `private=` keeps Lock-in app phrases out of the log ([[hub-lockin]]).

Dec 27: an outage is logged once (and once when it works again), and the bot token never reaches the log (`why()`). It wrote the token every 15 s during a 14 h drop. Tests: `tests/test_live_dec27.py`.
