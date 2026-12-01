---
type: code
area: skills
path: skills/buzz.py
summary: "whats_the_buzz: what people have been saying about a topic over the last 30 days"
aliases: [buzz.py]
tags: [code, skills]
updated: 2026-12-01
---
# skills/buzz.py

whats_the_buzz: what people have been saying about a topic over the last 30 days.

## Docstring (more)
A small, keyless take on last30days-skill by Matt Van Horn
(github.com/mvanhorn/last30days-skill, MIT License, Copyright (c) 2026 Matt
Van Horn). Like it, this asks several communities at once (Hacker News via
Algolia, Reddit, Polymarket betting odds and web news), ranks by engagement,
and leaves the summary to the model. The Hacker News query trick (all words
but the first optional, low-score stories dropped) is from its hackernews.py.

Hikari says a short summary; the full brief with links goes to Telegram if
the bot is set up.

## Public names
- `gather`
- `brief`
- `whats_the_buzz`

## Uses
`skills.web_search`

## Tests
`tests/test_buzz.py`

## Lines
147

Part of [[Skills]]
