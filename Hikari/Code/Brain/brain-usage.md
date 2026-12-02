---
type: code
area: brain
path: brain/usage.py
summary: "Counts the tokens Hikari sends to the AI models, so savings can be measured"
aliases: [usage.py]
tags: [code, brain]
updated: 2026-12-02
---
# brain/usage.py

Counts the tokens Hikari sends to the AI models, so savings can be measured.

## Docstring (more)
Free models are counted by size (about 4 characters a token: close enough to
compare one day with another); Claude by the real numbers it sends back.
Totals per day and per brain are kept in memory/token_use.json, and each call
prints a line like "[tokens] Groq openai/gpt-oss-120b ~1,850 in, ~40 out (today ~52k)".
"Saved" counts requests answered with no model at all (a direct command or a
cached answer), with a rough guess of what each would have cost.

## Public names
- `estimate`
- `add`
- `saved`
- `today`
- `summary`

## Lines
96

Part of [[Brain MOC]]

Dec 2: `begin(question, device)` / `end()` (called by `llm.think_stream`, `device` = pc/hub/telegram) write one line per request to `memory/requests.jsonl` via [[stats_log]]; `stats()` summarizes it.
