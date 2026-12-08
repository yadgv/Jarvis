---
type: log
tags: [handoff, ai]
summary: "Current task baton between Claude and Gemini; read first, update when you stop"
updated: 2026-12-08
---
# Handoff

Overwrite this when you stop working. Keep it short.

- **Agent:** Claude
- **Task (thread ax4yte):** Dec 8: council of AIs (`council.py`, [[council]], [[skills-council]], `Hub.council`): "ask the council ..." -> free models answer, rank each other blind, a chair decides; "with Claude" = Claude chairs.
- **Branch / PR:** claude/project-thread-ax4yte
- **Dec 8 (2):** council votes on hub autonomy calls, Hikari offers the council, + NVIDIA/Z.ai/Cohere providers, guide [[Free AI keys]].
- **Next:** ziad: add free keys ([[Free AI keys]]), restart PC Hikari + "Hikari, update yourself" on the hub, then try "ask the council: ...". More free keys (Cerebras, Gemini, Mistral) = more varied council.
- **Task:** Dec 8: hub autonomy, `hub/autonomy.py`: auto-unsubscribe from never-opened promo senders, auto-add gym/runs and dated email items to iCloud ("Hikari:" titles), voice undo/stop controls.
- **Branch / PR:** claude/project-thread-yhhx3m
- **Next:** ziad: "Hikari, update yourself" on the hub. Watch the first daily runs (7 AM habits, 11 AM promos) in "update me" / Telegram. Tune habit defaults via `habits.json`.
- **Other task (thread 7f0vbd):** Dec 8: hub talks to Claude with the PC off ([[hub-hub_claude]], `hub/install_claude_hub.sh`: Claude Code in Docker on the subscription, API key fallback, 60/month cap).
- **Branch / PR:** claude/project-thread-7f0vbd
- **Next:** installed and tested Dec 8 (~10 s per answer). Watch hub RAM while it runs.
- **Watch out:** container is ~900 MB RAM cap on a 2 GB Nano; if the hub gets slow, lower it or switch to the API key.
- **Task:** Dec 8: proactive Hikari (hub/proactive.py): nudger + why log + digest, evening preview, leave-now, study nudges. Next PRs in the same thread: email bills/deadlines/packages, health nudges + routine learning + follow-ups.
- **Branch / PR:** claude/project-thread-pdstxw
- **Next:** ziad: "Hikari, update yourself" on the hub. Optional keys.env: HUB_EVENING, HUB_STUDY_HOUR, HUB_NUDGE_QUIET, HUB_NUDGES_PER_HOUR, HUB_EVENT_HEADSUP.
- **Other task (thread nivusr):** Dec 8: "know when he's addressed". PC: name wake needs a second no-hint Whisper reading; bare-name wake -> first sentence judged ([ignore] allowed), no "didn't catch that" after a silent false wake; follow-up 10 s. Hub: `woke_for_me` judge after bare-name wake; `hub/mute.py` (button on GPIO, "mute"/"stop listening", phone/Telegram "unmute").
- **Branch / PR:** claude/project-thread-nivusr
- **Next:** ziad: restart PC Hikari, "Hikari, update yourself" for the hub; wire mute button (pin 7 + pin 17, 10k pin 7 -> GND) and add `HUB_MUTE_GPIO=216` to keys.env. Check jarvis.log `without the hint` lines for dropped real calls.
- **Watch out:** 7 tests fail in the cloud container on main too (calendar/canvas/pdf deps). Gemini/Jules PRs: don't auto-merge; Claude reviews.
