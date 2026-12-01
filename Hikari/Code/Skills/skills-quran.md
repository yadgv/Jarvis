---
type: code
area: skills
path: skills/quran.py
summary: "Quran: read, search and listen (recited by Mishary Alafasy)"
aliases: [quran.py]
tags: [code, skills]
updated: 2026-12-01
---
# skills/quran.py

Quran: read, search and listen (recited by Mishary Alafasy).

## Docstring (more)
"Read Ayat al-Kursi", "what does 2:255 mean", "find the ayah about patience",
"play Surah Al-Kahf", "شغل سورة الملك", "stop the recitation".

Text comes from the free alquran.cloud API (Uthmani Arabic and the Saheeh
International English translation) and is saved once to memory/quran/, so
reading and searching work offline afterwards. Recitation is always a real
reciter's recording (cdn.islamic.network, everyayah.com as backup); the
assistant's own voice never recites. The ayat are always quoted from the
saved text, never written by the AI.

## Public names
- `load`
- `find_surah`
- `quran_read`
- `quran_search`
- `quran_play`
- `quran_stop`

## Uses
`brain`

## Tests
`tests/test_quran.py`

## Lines
323

Part of [[Skills]]
