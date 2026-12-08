---
type: code
area: skills
path: skills/council.py
summary: "'Ask the council ...' on the PC: runs council.py, speaks the verdict as is; last_council reads the debate back"
aliases: [council.py]
tags: [code, skills]
updated: 2026-12-08
---
# skills/council.py

Tools `ask_council` (question, with_claude) and `last_council`. `skills.route` sends "ask the council / council: / let the council decide" straight to `ask_council` (before think-hard); `brain/llm.py` speaks a result starting with `council.DONE` as is. Engine: [[council]]. Tests: `tests/test_council.py`.
