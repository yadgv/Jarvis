---
type: code
area: skills
path: skills/recap.py
summary: "'What did I do today?': a recap of the day from Hikari's own log"
aliases: [recap.py]
tags: [code, skills]
updated: 2026-12-01
---
# skills/recap.py

'What did I do today?': a recap of the day from Hikari's own log.

## Docstring (more)
"What did I do today?"        "What did we do yesterday?"
    "Recap my day"

Reads jarvis.log (everything Hikari printed, with times): what he asked and
which tools ran. Nothing new is recorded for this; the log is already kept.

## Public names
- `day_events`
- `daily_recap`

## Tests
`tests/test_recap.py`

## Lines
76

Part of [[Skills]]
