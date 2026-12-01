---
type: code
area: brain
path: brain/backup.py
summary: "Backup brain: a free model on OpenRouter, used when Claude can't answer (credits ran out, key problem, rate limit)"
aliases: [backup.py]
tags: [code, brain]
updated: 2026-12-01
---
# brain/backup.py

Backup brain: a free model on OpenRouter, used when Claude can't answer (credits ran out, key problem, rate limit). OpenRouter speaks the OpenAI chat format, so this talks to it with plain `requests`.

## Docstring (more)
Free models allow 20 requests a minute and 50 a day (1000 a day once you've
bought $10 of OpenRouter credits at any point). One spoken reply that uses a
tool counts as two requests.

## Public names
- `claude_unavailable`
- `available`
- `ProviderError` (class)
- `openrouter_target`
- `error_text`
- `stream_round`
- `parse_args`

## Uses
`brain`

## Tests
`tests/test_backup.py`

## Lines
219

Part of [[Brain MOC]]
