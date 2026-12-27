---
type: reference
tags: [testing, ci]
summary: "How to test Hikari: pytest, test bench, talk tests, CI"
updated: 2026-12-27
---
# Testing

- `pytest` : unit tests in `tests/` (~100 files, no mic or key needed). Run one: `pytest tests/test_govee.py -q`
- `python run_tests.py --offline` : test bench of real questions ([[run_tests]], `testbench/`)
- `python talk_tests.py` : Hikari talks to an AI playing ziad, graded ([[talk_tests]])
- Hub: py3.8 compile of `hub/*.py updater.py govee.py` + shellcheck (CI)
- CI: see [[CI and updates]]. PRs auto-merge when green.
- `tests/conftest.py` points `config.MEMORY_DIR` at a temp folder (set at import, then a fresh one per test via `private_memory`), so tests never touch the real `memory/` (history, settings, keys).
- Log-driven fixes get a `tests/test_log_<date>.py` file.
- Dec 3: `tests/phrases.txt` + `tests/test_phrases.py` (B3): ~90 PC and 15 hub real phrases → what the no-model patterns must do (tool name, or reply regex on the hub, `-` = goes to the model). Add a line whenever the logs show a misroute; don't add new patterns (freeze).
- Dec 3 (C2): `audio_tests.py` runs his real recordings through wake word → Whisper → fast routing on the PC (local only, not CI). Recordings + `cases.txt` live in `memory/test_audio/` (or `HIKARI_TEST_AUDIO`), git-ignored (`*.wav` too). Record with `python3.13 audio_tests.py --record <name> "<words>" [--expect-wake no] [--tool say]`; reports go to `memory/test_audio/reports/`.
- Dec 9: `conftest.no_windows` (autouse) stubs every way to open a tab, file or Explorer window, since tests also run on his PC (self-upgrade gate). Later Dec 9: only programs in `SAFE_EXES` really start (others run as a no-op; `cmd`/PowerShell only without `start`/URLs); `os.system`, key presses, mouse/window moves, LockWorkStation, ShellExecute and pyautogui are no-ops. A test that needs a new tool adds it to `SAFE_EXES`.

- Dec 27: the full suite runs on his PC again (it crashed or hung there, so the self-upgrade gate could not pass): `conftest.no_real_camera_or_speakers` keeps desk/wall mode off the real webcam and speakers, and real `*_API_KEY` variables are dropped before `config` loads.
