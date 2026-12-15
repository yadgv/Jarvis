---
type: code
tags: [code, brain]
summary: "Learns from corrections: 'no, I said Tuesday' -> one saved lesson that goes into later prompts"
updated: 2026-12-15
path: brain/lessons.py
area: brain
aliases: [lessons.py]
---
# brain/lessons.py

When he corrects Hikari (`CORRECTION` regex: "no, that's wrong", "I said...", "stop adding...", "why did you..."), [[brain-llm]] calls `learn()` with the exchange before it; a free model (`complete(free_only=True)`) writes one third-person rule, or `none`. Saved in `memory/lessons.json` (max 60, near copies refreshed, `seen` count). `prompt_lines()` puts up to 4 matching lessons (+ the newest, for 3 days) in the system prompt. Off: `LESSONS = False`. The hub gets them with the facts sync ([[room_hub]]) and uses matching ones too. Tests: tests/test_lessons.py.

Part of [[Brain MOC]]
