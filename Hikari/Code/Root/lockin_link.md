---
type: code
area: root
path: lockin_link.py
summary: "PC side of the Lock-in app: passes its phrases straight to the hub"
aliases: [lockin_link.py]
tags: [code, root]
updated: 2026-12-26
---
# lockin_link.py

`answer(text)` returns the hub's reply, or None when it isn't a Lock-in phrase. Hub off = "I can't reach the hub, sir", never a model.
Called in [[main]] (before "You:" is printed), [[telegram_bot]] and at the top of `think_stream` ([[brain-llm]]). [[room_context]] and the wake log skip these phrases. Goal names and times: `memory/lockin.json`, refreshed every 10 min by [[room_hub]]'s heartbeat. No file = does nothing. Hub side: [[hub-lockin]].
