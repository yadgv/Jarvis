---
type: reference
tags: [memory, data]
summary: "What each file in memory/ holds (git-ignored runtime data)"
updated: 2026-12-02
---
# Memory files

`memory/` is git-ignored runtime state on the PC.

| File | Holds | Code |
|---|---|---|
| history.json | recent conversation | [[brain-memory]] |
| facts.json | long-term facts about ziad | [[brain-memory]], [[brain-auto_memory]] |
| settings.json | voice/GUI settings | [[brain-settings]] |
| answer_cache.json | reused answers | [[brain-cache]] |
| token_use.json | token counts | [[brain-usage]] |
| requests.jsonl | one line per request (Stats page) | [[stats_log]] |
| language.json | current language | [[brain-language]] |
| prayer_times.json | next 8 days of prayers | [[skills-prayer]] |
| briefing.json | last morning briefing | [[skills-briefing]] |
| rag.sqlite3 | file search index | [[skills-my_files]] |
| whiteboard.json, last_document.json, file_undo.json | last drawing / doc / file undo | [[skills-whiteboard]], [[skills-documents]], [[skills-files]] |
| update_state.json | updater state | [[updater]] |
| reminders.json, macros, habits | per-skill saves | [[skills-reminders]], [[skills-macros]], [[skills-habits]] |
| smart-turn-*.onnx, voice_clips, wake_replies | models and audio | [[audio-smart_turn]], [[audio-wake_reply]] |

On the Nano (`~/.jarvis-hub/`): `activity.jsonl` + `activity_seen.json` (what it did on its own, when he last asked) `mail_seen.json` (email already seen), `ideas_pending.md` + `ideas_seen.json` (weekly ideas): [[hub-hub_tasks]].
