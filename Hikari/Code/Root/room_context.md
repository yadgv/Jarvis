---
type: code
area: root
path: room_context.py
summary: "'Third person in the room' (off by default: ROOM_CONTEXT in config.py)"
aliases: [room_context.py]
tags: [code, root]
updated: 2026-12-26
---
# room_context.py

'Third person in the room' (off by default: ROOM_CONTEXT in config.py).

## Docstring (more)
While waiting for "Hey Hikari", the last ROOM_CONTEXT_SECONDS of sound are
kept in memory (audio/wakeword.py). When you call him, that audio is turned
into text on this PC while you're talking, and handed to Claude as background
for this one question, so "Hikari, what do you think?" or "settle this for us"
works. It's never saved, and never added to the conversation history.
Idea from isair/jarvis ("A third person in the room").

## Public names
- `start`
- `result`
- `note`

## Uses
`audio`, `audio.stt`

## Tests
`tests/test_room_context.py`

## Lines
52

Part of [[PC Hikari]]
Dec 26: Lock-in app phrases go through [[lockin_link]].
