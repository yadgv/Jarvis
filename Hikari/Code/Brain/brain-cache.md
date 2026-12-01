---
type: code
area: brain
path: brain/cache.py
summary: "Answers Hikari has already worked out, reused instead of asking a model again"
aliases: [cache.py]
tags: [code, brain]
updated: 2026-12-01
---
# brain/cache.py

Answers Hikari has already worked out, reused instead of asking a model again.

## Docstring (more)
Two kinds, both in memory/answer_cache.json:

  jobs     The output of a one-off generation job (llm.complete with cache=True):
           a whiteboard diagram for "LED wiring to an Arduino Uno", a 3D model,
           pointer guide steps. Keyed by the job's instructions plus the request's
           words in any order, so "wire an LED to an Arduino" and "Arduino LED
           wiring" share one entry. Kept 30 days.
  answers  Spoken replies to standalone questions that used no tool and don't
           depend on the time, his data or the conversation ("how many ounces in
           a pound", "what's the capital of Peru"). Kept 7 days.

Anything about now (weather, time, news, prices, calendar, email, the screen),
about him ("my", "I"), about earlier talk ("it", "that", "again") or meant to be
different each time (jokes, stories, ideas) is never cached.

## Public names
- `words`
- `forget`
- `job_key`
- `get_job`
- `put_job`
- `reuse`
- `cacheable_question`
- `get_answer`
- `put_answer`

## Uses
`brain`

## Lines
182

Part of [[Brain MOC]]
