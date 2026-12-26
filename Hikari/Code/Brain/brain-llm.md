---
type: code
area: brain
path: brain/llm.py
summary: "The brain: Claude, conversation memory, and tools (see skills/)"
aliases: [llm.py]
tags: [code, brain]
updated: 2026-12-26
---
# brain/llm.py

The brain: Claude, conversation memory, and tools (see skills/).

`_humanize()` cuts stiff openers (Understood, Certainly). Prompt ends with `config.PERSONA_REMINDER`. Drops stock assistant closers ("Anything else?", "Hope this helps") after a real answer: `_CANNED` / `_canned()`.

## Public names
- `fragment`
- `complete`
- `clip_last_reply`
- `think_stream`
- `run_job`
- `think`
- `reset`

## Uses
`brain`, `skills`

## Lines
982

Part of [[Brain MOC]]

When every tool in a round only started a background job, the free-model turn stops there and says `STARTED_LINE` ("On it, sir...") with no second model call (Dec 1: Groq 429s).

Dec 3: `_chain` passes a rate-limited (429) model's turn to the next one even after part of the reply was spoken (`_resume` tells it what was said); if all fail after speaking, it keeps what was said instead of raising. System prompt: never make up progress on a job.
Dec 8: a direct tool result starting with `self_upgrade.DONE` is spoken as is (no model).
Dec 26: `think_stream` hands Lock-in app phrases to [[lockin_link]] before any model, history or stats.
