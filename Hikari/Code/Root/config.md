---
type: code
area: root
path: config.py
summary: "All settings in one place"
aliases: [config.py]
tags: [code, root]
updated: 2026-12-02
---
# config.py

All settings in one place. Change these when porting to the Raspberry Pi.

## Lines
381

Part of [[PC Hikari]]

Dec 2: `SYSTEM_PROMPT` has the personality: own opinions, one-line pushback with a better idea, then does what ziad decides; joins up facts/calendar. `PERSONA` (first part of `SYSTEM_PROMPT`) makes him sound like a friend, not an assistant (~170 words with 3 tone examples; `PERSONA_REMINDER` goes at the end of the prompt). Also used by brain/local_llm.py.
