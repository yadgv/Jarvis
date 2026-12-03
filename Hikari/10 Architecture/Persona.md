---
type: note
tags: [architecture, persona]
summary: "One persona for PC and hub: persona/persona.txt + reminder.txt, read by config.py and hub/nano_hub.py"
updated: 2026-12-03
---
# Persona

B1 in [[Issues and fix plan]] (Dec 3). The persona text lives once, in `persona/persona.txt` (who Hikari is, tone, banned phrases, tone examples) and `persona/reminder.txt` (the last line of every prompt). Edit those files, never the code.
- PC: `config.PERSONA` / `config.PERSONA_REMINDER` read them ([[config]]); used by the main prompt, [[brain-local_llm]] and the answer cache key ([[brain-cache]]).
- Hub: [[hub-nano_hub]] `PERSONA` = its opinions/pushback line + the same text; `SYSTEM` ends with the reminder. Plain data, so the hub stays Python 3.8 + stdlib.
- Quick commands (time, date, hello) and their replies: `persona/commands.json` via [[quick_replies]] (Dec 3). Hub's date now reads like the PC's ("Thursday the 3rd of December"); hub's loose "the time" match is gone.
- Next (one per PR, when touched): timers/prayer replies as data.
A persona change hits PC and hub at once; the hub's rollback ([[CI and updates]]) covers a bad one.
