---
type: code
area: brain
path: brain/memory.py
summary: "Memory that survives restarts"
aliases: [memory.py]
tags: [code, brain]
updated: 2026-12-16
---
# brain/memory.py

Memory that survives restarts.

## Docstring (more)
- history.json: the recent conversation, so Hikari picks up where you left off.
  It's ignored if it's older than HISTORY_MAX_AGE_HOURS.
- facts.json: lasting facts about you ("my sister is called Mona"), saved
  when you ask Hikari to remember something and given to him on every request.

Both live in the memory/ folder, which git ignores.

## Public names
- `load_history`
- `save_history`
- `is_junk`
- `load_facts`
- `add_fact`
- `remove_facts`
- `terms`
- `relevant_facts`

## Tests
`tests/test_memory.py`, `tests/test_smarter_wave4.py`

Wave 4 recall: `terms()` strips plural/tense endings and maps more synonyms (mum/mother, born/birthday, allergic/allergy, favourite/like, test/exam...). `add_fact` drops an older fact whose words the new one fully covers (one version, not two).

## Lines
161

Part of [[Brain MOC]]
