---
type: code
area: audio
path: audio/wake_reply.py
summary: "What Hikari says when you call him: 'Sir?', 'Yes, sir?'"
aliases: [wake_reply.py]
tags: [code, audio]
updated: 2026-12-01
---
# audio/wake_reply.py

What Hikari says when you call him: only "Sir?" or "Yes, sir?" (Arabic: "نعم؟" / "نعم سيدي؟"), instead of a beep.

## Docstring (more)
The clips are made once in the Hikari voice (Fish Audio) and kept in
memory/wake_replies, so answering is instant. Offline, or before they're
made, the local voice is used; if that isn't ready either, the old beep.
In game mode he just beeps (quieter, shorter, doesn't talk over the game).

## Public names
- `phrases`
- `all_phrases`
- `prepare`
- `start`
- `pick`
- `play`
- `strip_echo`
- `clear`

## Uses
`audio`, `brain`, `skills`

## Tests
`tests/test_wake_reply.py`

## Lines
181

Part of [[Audio MOC]]
