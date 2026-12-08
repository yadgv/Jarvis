---
type: code
area: hub
path: hub/routines.py
summary: "Learns light/routine commands he does at the same time most days and offers to automate them; follows up on 'I need to ...'"
aliases: [routines.py]
tags: [code, hub, proactive, habits]
updated: 2026-12-08
---
# hub/routines.py

- `RoutineLearner`: `Hub._learn` notes each light on/off or routine (focus, mood, movie, party, morning, sleep) in `habits_seen.jsonl`. Same command on `HUB_ROUTINE_DAYS` (4) of the last 14 days within ±20 min → asked once, 5-25 min before: "you usually ... want me to do it automatically?" Yes → runs it daily at that time when he's home and hasn't done it (why-logged); no → never asked again. "What do you do automatically", "stop doing focus mode automatically". State `routines.json`.
- `FollowUps`: "I need/have/should/gotta to X" (not questions, not timers/bed/know/check...) → `followups.json`. Next day at `HUB_FOLLOWUP_HOUR` (18) one question a day: "did you get to it?" yes closes, no asks again (max 3). "What's on my list", "I finished X".
- Yes/no answers count for 15 min after the question (needs the wake word).

Health nudges live in [[hub-proactive]] `Health`. Tests: `tests/test_hub_routines.py`.
