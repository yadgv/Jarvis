---
type: code
area: root
path: quick_replies.py
summary: "No-model quick commands (time, date, hello) shared by PC and hub, from persona/commands.json"
aliases: [quick_replies.py]
tags: [code, root]
updated: 2026-12-03
---
# quick_replies.py

B1 step 2 ([[Persona]]). `answer(text, device, now)` → (name, reply) from `persona/commands.json` (regex `ask`, optional `not`, `reply` with {time} {weekday} {day} {month}, `on` = pc/hub). Used by [[brain-offline]] `_command` and [[hub-nano_hub]] `fixed_command`. Python 3.8, stdlib. Covered by `tests/phrases.txt`.
