---
type: log
tags: [handoff, ai]
summary: "Current task baton between Claude and Gemini; read first, update when you stop"
updated: 2026-12-08
---
# Handoff

Overwrite this when you stop working. Keep it short.

- **Agent:** Claude
- **Task:** Dec 8: "know when he's addressed". PC: name wake needs a second no-hint Whisper reading; bare-name wake -> first sentence judged ([ignore] allowed), no "didn't catch that" after a silent false wake; follow-up 10 s. Hub: `woke_for_me` judge after bare-name wake; `hub/mute.py` (button on GPIO, "mute"/"stop listening", phone/Telegram "unmute").
- **Branch / PR:** claude/project-thread-nivusr
- **Next:** ziad: restart PC Hikari, "Hikari, update yourself" for the hub; wire mute button (pin 7 + pin 17, 10k pin 7 -> GND) and add `HUB_MUTE_GPIO=216` to keys.env. Check jarvis.log `without the hint` lines for dropped real calls.
- **Watch out:** 7 tests fail in the cloud container on main too (calendar/canvas/pdf deps). Gemini/Jules PRs: don't auto-merge; Claude reviews.
