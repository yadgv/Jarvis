---
type: code
area: hub
path: hub/chat_log.py
summary: "Chat history: every question the hub answers + reply, for the phone History page and .txt download"
aliases: [chat_log.py]
tags: [code, hub, phone]
updated: 2026-12-08
---
# hub/chat_log.py
One JSON line per turn in `~/.jarvis-hub/chat.jsonl`: `t`, `src` (voice/phone/telegram), `q`, `a`, optional `detail` (the council's full debate, folded on the History page). Newest 5000 kept. `record()`, `load(path, days, query=)`, `as_text(turns)` (transcript grouped by day). Written by `Hub.answer` ([[hub-nano_hub]]), served by `/history` ([[hub-phone_api]]). Python 3.8, stdlib. Tests: `tests/test_phone_api.py`.
PC-only chats (PC answered at the desk, not through the hub) are not in it yet.
