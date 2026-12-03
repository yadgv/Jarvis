---
type: code
area: root
path: config.py
summary: "All settings in one place"
aliases: [config.py]
tags: [code, root]
updated: 2026-12-03
---
# config.py

All settings in one place. Change these when porting to the Raspberry Pi.

## Lines
382

Part of [[PC Hikari]]

Dec 2: `SYSTEM_PROMPT` has the personality: own opinions, one-line pushback with a better idea, then does what ziad decides; joins up facts/calendar. `PERSONA` (first part of `SYSTEM_PROMPT`) makes him sound like a friend, not an assistant (~170 words with 3 tone examples; `PERSONA_REMINDER` goes at the end of the prompt). Also used by brain/local_llm.py.

Dec 2: Hikari's English Fish voice is now `536d3a5e000945adb7038665781a4aca` (`FISH_VOICE_ID` and `VOICES["jarvis"]`); the old one is `VOICES["old"]`. hub/nano_hub.py reads `FISH_VOICE_ID` from here.
Dec 3: `PERSONA` and `PERSONA_REMINDER` now come from `persona/*.txt`, shared with the hub ([[Persona]]).
