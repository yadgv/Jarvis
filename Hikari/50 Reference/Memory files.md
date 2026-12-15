---
type: reference
tags: [memory, data]
summary: "What each file in memory/ holds (git-ignored runtime data)"
updated: 2026-12-15
---
# Memory files

`memory/` is git-ignored runtime state on the PC.

| File | Holds | Code |
|---|---|---|
| history.json | recent conversation | [[brain-memory]] |
| facts.json | long-term facts about ziad | [[brain-memory]], [[brain-auto_memory]] |
| lessons.json | lessons from his corrections | [[brain-lessons]] |
| open_loops.json | to-dos already turned into reminders (12 h dedupe) | [[brain-open_loops]] |
| settings.json | voice/GUI settings | [[brain-settings]] |
| answer_cache.json | reused answers | [[brain-cache]] |
| token_use.json | token counts | [[brain-usage]] |
| requests.jsonl | one line per request (Stats page) | [[stats_log]] |
| language.json | current language | [[brain-language]] |
| self_suggest.json | time of the last weekly ideas run | [[skills-self_suggest]] |
| prayer_times.json | next 8 days of prayers | [[skills-prayer]] |
| briefing.json | last morning briefing | [[skills-briefing]] |
| rag.sqlite3 | file search index | [[skills-my_files]] |
| whiteboard.json, last_document.json, file_undo.json | last drawing / doc / file undo | [[skills-whiteboard]], [[skills-documents]], [[skills-files]] |
| update_state.json | updater state | [[updater]] |
| reminders.json, macros, habits | per-skill saves | [[skills-reminders]], [[skills-macros]], [[skills-habits]] |
| smart-turn-*.onnx, voice_clips, wake_replies | models and audio | [[audio-smart_turn]], [[audio-wake_reply]] |

On the Nano (`~/.jarvis-hub/`): `activity.jsonl` + `activity_seen.json` (what it did on its own, when he last asked) and `mail_seen.json` (email already seen), `calendar_pending.json` (study blocks offered / declined): [[hub-hub_tasks]]. `calendar_auto.json` (events it added on its own, for undo), `unsubscribed.json`, `habits.json` (optional gym/run override): [[hub-autonomy]]. `agency.json` (level, daily counts), `agency.jsonl` (what it did + undo), `agency_queue.json` (emails waiting to send), `agency_followups.json`, `contacts.json` (people he emailed), `chores.json`: [[hub-agency]]. `council.jsonl` (each council's full debate, newest 200; also `memory/council.jsonl` on the PC): [[council]]. `upgrade_queue.json` ("upgrade yourself" waiting for the PC), `upgrades/` (work copies), `claude-work` + `git-askpass.sh`: [[hub-hub_upgrade]].
Mind ([[mind]]): `memory/mind/` on the PC, `~/.jarvis-hub/mind/` on the Nano: note folders, `Today.md`, `state.json`, `vectors.json`.
PC self-upgrade: `memory/upgrades.jsonl` (proposals, council votes, results, undos), `memory/self_upgrade.json` (last auto run, runs today), `memory/upgrades/` (work copies): [[skills-self_upgrade]].
| permissions.json | `always_allow`: tools that skip the ask-first question (edit by hand) | [[brain-permissions]] |
| screen_time.json | seconds per app/site label per day (30 days), limits, warned | [[skills-screen_time]] |
| study_log.json | focused study minutes per day | [[skills-study]], [[skills-school]] |
| school_headsup.json | day the evening Canvas heads-up last ran | [[skills-school]] |
| layouts.json | named window layouts + `last session` (autosaved every 10 min) | [[skills-layouts]] |
| weekly_review.json | ISO week the Sunday review was last sent | [[skills-weekly_review]] |
