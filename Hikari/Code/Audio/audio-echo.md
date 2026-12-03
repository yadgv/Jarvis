---
type: code
area: audio
path: audio/echo.py
summary: "What the PC just said aloud, so the room hub doesn't take it as ziad's words"
aliases: [echo.py]
tags: [code, audio, hub]
updated: 2026-12-03
---
# audio/echo.py

[[audio-tts]] `synthesize()` notes each line (`said`). [[room_hub]] `/ask` drops hub text that `is_echo` (3+ words running in order inside a line said in the last 60 s; the last, misheard word may differ) and answers `{"ignored": true}`; [[hub-nano_hub]] then says nothing and keeps listening. Stdlib only.

## Public names
- `said`, `is_echo`
