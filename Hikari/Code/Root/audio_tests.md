---
type: code
area: root
path: audio_tests.py
summary: "Local-only recorded-audio tests: his WAVs through wake word, Whisper and fast routing"
aliases: [audio_tests.py]
tags: [code, root, testing]
updated: 2026-12-03
---
# audio_tests.py

C2 in [[Issues and fix plan]]. `--record NAME WORDS` saves a 16 kHz WAV + a `cases.txt` line (`name | wake | words regex | tool`) in `memory/test_audio/` (git-ignored; never commit his voice). A plain run feeds each WAV through the PC's openWakeWord ([[audio-wakeword]]), Whisper ([[audio-stt]]), `main.strip_name` and [[brain-offline]] `_command`, and writes a table to `memory/test_audio/reports/`. `check()` takes the pipeline as functions, so `tests/test_audio_tests.py` runs it in CI with fakes. See [[Testing]].
