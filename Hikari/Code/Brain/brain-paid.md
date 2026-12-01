---
type: code
area: brain
path: brain/paid.py
summary: "Ask before using the paid AI (Claude)"
aliases: [paid.py]
tags: [code, brain]
updated: 2026-12-01
---
# brain/paid.py

Ask before using the paid AI (Claude).

## Docstring (more)
Groq's free models do almost everything. When only Claude can do something
(the free ones failed, or it needs to see the screen), Hikari asks first:
"The free models couldn't manage that, sir. Shall I use Claude? It costs a
little." A yes covers that one request (a whole screen task counts as one,
however many steps it takes); "yes, always" turns the question off, and so
does unticking "Ask before using paid AI" in Settings.

## Public names
- `PaidNeeded` (class)
- `ask_first`
- `allowed`
- `asked`
- `waiting`
- `answer`
- `straight_to_claude`
- `carry`
- `set_for_thread`
- `reset`

## Uses
`brain`

## Tests
`tests/test_paid_and_tasks.py`

## Lines
114

Part of [[Brain MOC]]
