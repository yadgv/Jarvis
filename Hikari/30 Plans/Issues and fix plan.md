---
type: plan
tags: [plan, issues]
summary: "Every issue from the Dec 3 code + ideas critiques and Known issues, each with a fix plan, effort and priority"
updated: 2026-12-08
---
# Issues and fix plan

Sources: Dec 3 cold code critique, Dec 3 cold ideas critique, [[Known issues]].
Effort: S = under an hour, M = a session, L = several sessions. Priority: P1 = do next, P2 = soon, P3 = later or maybe.
Theme: **make what exists reliable before adding more.**

## A. Reliability (open bugs)

| # | Issue | Fix plan | Effort | Pri |
|---|---|---|---|---|
| A1 | ✅ Check built Dec 3 ([[mic_health]]); ziad confirms. Hub goes deaf (Whisper hears only "you"/".") ([[hub-nano_hub]]) | Hub already unmutes + sets 100% at start. Add a self-check every 10 min: if 5 recordings in a row are near-silent, log it, re-run the unmute and say "my mic seems off" once. ziad confirms on the Nano. | S | P1 |
| A2 | ✅ Built Dec 3 ([[mic_health]]). PC mic reads pure silence / MME 'no driver' ([[audio-recorder]]) | `check_mic` switches mics. Add the same rolling silence check at runtime (not just startup), and a one-line tip about Windows mic privacy. | S | P1 |
| A3 | Hub follow-up window + talking-to-me check untested | ziad does a 2-min test (back-and-forth, someone talking nearby). Record it (see C2) so it becomes a regression test. | S | P1 |
| A4 | Persona v2 not checked live | ziad says yes/no after a day of use. Folds into B1 (one persona). | S | P2 |
| A5 | ✅ Dec 3 ([[brain-paid]]). Screen tasks stall waiting for paid-call approval | Keep asking (rule), but ask once per task, show it on the orb + phone, and time out to "I'll skip that" after 60 s. | S | P2 |
| A6 | 🔄 Dec 3: [[quiet]] helper; hub, hub_tasks, telegram_bot, usage converted; rest when touched. ~100 silent `except: pass` left (worst fixed #213) | Replace with a tiny `quiet(tag)` helper that logs at debug level, file by file when touched. Never a big-bang change. | M | P3 |
| A7 | GitHub Actions sometimes never starts on a PR | Documented workaround (check `actions/runs?head_sha=`, push a real commit). Nothing more. | S | P3 |
| A8 | ✅ Already done (icon-180.png). Phone web app icon is SVG (iOS needs PNG) | Add a 180px PNG apple-touch-icon. Good Gemini task. | S | P3 |
| A9 | Govee needs `GOVEE_API_KEY`; Nano Bluetooth can't scan; OneDrive Errno 2 | ziad's side (key, Controlled Folder Access). Bluetooth: drop unless a BT device is needed. | S | P3 |

## B. Architecture

| # | Issue | Fix plan | Effort | Pri |
|---|---|---|---|---|
| B1 | ✅ Dec 3: persona prompt + time/date/hello commands shared ([[Persona]], [[quick_replies]]); timers/prayer when touched. Two brains: PC and hub have separate prompts/persona, fixes made twice | One shared `persona/` (prompt text, quick-command patterns, replies) as plain data files both read. Hub stays 3.8 + stdlib, so share data, not code. Move one piece per PR, starting with the persona prompt. | L | P1 |
| B2 | `brain/llm.py` (~1.1k lines) and `hub/nano_hub.py` (~1.6k) are huge and duplicate logic | After B1: split llm.py into routing / tool loop / history; split nano_hub into audio loop / commands / PC bridge. Pure moves, tests unchanged. | L | P2 |
| B3 | ✅ Phrase tests Dec 3 (`tests/phrases.txt`); first catch: "time in Tokyo" gave local time (fixed). Tool picking relies on ~40 hand-tuned text patterns | Freeze new patterns. Keep only fast, cheap ones (lights, volume, timers); send the rest to the model's tool call. Add a test file of ~100 real phrases → expected tool, so changes can't silently break picks. | M | P2 |
| B4 | Unpinned libs | Done: next-major caps (#213). Raise a cap only after testing. | - | done |
| B5 | pytest overwrote real conversation history | Done: temp memory dir in conftest (#213). | - | done |

## C. Process and testing

| # | Issue | Fix plan | Effort | Pri |
|---|---|---|---|---|
| C1 | ✅ Dec 3: review rule + hub soak, rollback on crash/hang, watchdogs, backup, no apt upgrade. Auto-merge + auto-update ships unreviewed code (incl. Gemini PRs) to PC and Nano | Keep auto-merge for Claude PRs. Gemini/Jules PRs need a Claude review comment before merge. Nano 3 AM update pulls only a `stable` tag (moved after a day on the PC with no new errors in the log review); add "Hikari, roll back" to the previous tag. | M | P1 |
| C2 | ✅ Runner built Dec 3 (`audio_tests.py`, local only); ziad records the WAVs. No recorded-audio end-to-end tests | Save 20-30 short WAVs (wake, commands, Arabic, background talk, silence). A test feeds them through wake → STT → tool pick with fakes for TTS/LLM and checks the result. Runs in CI on the PC side. | M | P1 |
| C3 | ✅ Logging done Dec 3 (set target after a week of data). No latency target | Target: wake word → first audio < 1.5 s (PC and hub). Log the timing on every turn to stats_log; Stats page shows p50/p90. Regressions show in the daily log review. | S | P1 |
| C4 | ✅ Counting since Dec 3 (review ~Jan 2). No usage-based pruning | Count tool calls per skill in stats_log. After 30 days, list skills used 0-1 times; ziad decides cut/keep (see D3). | S | P2 |
| C5 | ✅ Dec 3 (`SELF_SUGGEST_FIXES_ONLY`). Weekly self-suggest feeds feature creep | Change it to suggest fixes only (from the log review + Known issues), not new features, until section A is clear. | S | P2 |

## D. Scope

| # | Issue | Fix plan | Effort | Pri |
|---|---|---|---|---|
| D1 | (Lifted Dec 8 by ziad.) Growing wider than reliable (61 skill files, ~42k lines) while Known issues stay open | Feature freeze: no new skills until A1-A3, C2, C3 are done. New ideas go to [[Inbox]]. | S | P1 |
| D2 | Overbuilt skill groups | Merge, one group per PR, keeping tool names as aliases: (1) screen + sight; (2) computer, ui_automation, quick_actions, pc_control, pointer, browser_bridge → `pc` + `pointer`; (3) whiteboard, diagram, visuals, hud, hudwin → `visuals`; (4) reminders, timers, jobs, sticky, suggestions → `reminders`; (5) three phone channels → web app + Telegram (drop the third if unused). Do this after C4 data, so unused ones are deleted instead of merged. | L | P2 |
| D3 | ✅ Dropped Dec 3 (systemd + Tegra watchdog instead). Pi 3 watchdog | Drop: the Nano runs systemd restart already. | S | P3 |
| ~~D4~~ | (Skipped Dec 3: ziad keeps both names and bare wake words.) Two names + four wake words → false triggers; Arabic Whisper weak on the Nano | Measure first: count false wakes per day per word for a week. Drop the worst two (likely the bare names, keep "Hey Nour"/"Hey Hikari"). Arabic STT goes to the PC when on; on the hub, Arabic requests use a cloud STT or say "ask me on the PC". | M | P2 |
| D5 | ✅ Dec 3 (phases 3-4 marked maybe). Projector phases 3-4 are research on a 2GB Nano | Already on hold. Keep phases 1-2 only; mark 3-4 as "maybe" in [[Projector and camera]]. | S | P3 |

## Order
1. D1 freeze, C3 latency logging, A1/A2 silence checks (S each).
2. C2 recorded-audio tests, then A3 using them.
3. C1 stable tag + Gemini review rule.
4. B1 shared persona, then B3 phrase tests.
5. C4 usage data → D2 merges/cuts → B2 file splits.

## Critique
Dec 3, second Claude thread. Blunt notes per item, then a revised order. **Approved by ziad Dec 3** (except D4: skipped, both names and bare wake words stay). Work follows the revised order below.

**Biggest gaps**
- **C1 needs auto-rollback, not a voice command.** If a bad update breaks the hub, "Hikari, roll back" can't be heard. Have the 3 AM updater keep the previous tag and revert by itself if the service crash-loops (e.g. 3 restarts in 10 min) or the first wake fails a self-test. The voice/phone command is the backup.
- **C1 "stable" tag gating is manual and will stall.** Make it automatic: move the tag after 24 h if the PC log's error count is not above its 7-day average. Also: the updater must never `apt upgrade` (the out-of-tree RTL8851BU Wi-Fi driver breaks on a kernel change), and should back up `memory/` before pulling.
- **C1 Gemini review rule changes the standing auto-merge rule.** Fine idea, but it's ziad's call; log it in [[Decisions log]] if he agrees.
- **C2 WAVs in a public repo.** Recordings of ziad's voice (and family in the background) would be public. Keep them out of git (PC folder or private storage) and run the WAV tests locally via `run_tests.py`, not in CI. CI can't cheaply run openWakeWord + Whisper anyway (model downloads, slow).
- **D3 Pi 3 watchdog: agree drop, but `Restart=always` only covers a crash.** It doesn't catch a hang, a dead Wi-Fi driver or a frozen kernel. Use systemd `WatchdogSec=` with an `sd_notify` ping from the hub loop, plus the Tegra hardware watchdog (`RuntimeWatchdogSec=` in system.conf). Same goal, no extra board.

**Per item**
- A1/A2: one shared check, not two. Split "digital zero" (dead device/driver: act now) from "very quiet" (maybe just a quiet room: only flag after N wakes with empty STT). 5 near-silent recordings will false-fire in a quiet room.
- A3: don't wait for C2. The 2-min live test is free; do it now and write down what failed.
- A5: also time out on the phone, and add "yes for screen tasks for the next hour" so a multi-step task doesn't ask again. Still one ask, per the cost rule.
- A6, A7, A8, A9: fine. A8 is a good Gemini/Jules first task.
- B1: right goal, but P1 is too early. A persona change hits PC and hub at once, so it should come after C1 rollback exists. Start with the prompt text only.
- B2: overkill. 1.1k/1.6k lines is big but not urgent, and pure moves add merge risk while Gemini works in the same files. P3; split only `nano_hub` and only when a fix touches it.
- B3: the phrase test file is the cheapest safety net in the plan: P1, text-only, runs in CI. But don't push more phrases to the model: that's more calls and more latency, against [[Cost first]] and C3. Keep patterns, freeze new ones, test them.
- C3: 1.5 s is a guess. Log per stage (wake → end of speech → STT → first LLM token → first audio) for a week, then set the target from the p50. One total number doesn't show what to fix.
- C4: start counting now in the same stats_log change as C3, so the 30 days run during the freeze. Count hub tool calls too.
- C5: fine.
- D1: good, but ziad hasn't approved it yet. Small fixes to existing skills stay allowed.
- D2: mostly overkill. Deleting unused skills (after C4) is the win; merging working files is churn with alias risk. Do deletes only; merge a group only if it keeps causing wrong tool picks in B3 tests.
- D4: dropping the bare names reverses the Nov 30 approved decision, so it's ziad's call after the data. Log each wake with the model name and whether a real command followed, or "false wake" can't be counted.
- D5: fine.

**Missing**
- Nano health when nobody's looking: free RAM/swap and SD card space (2 GB board, Whisper + logs). Add to the activity report.
- Who does what: tag S items Gemini can take (A8, B3 phrase file, C4 counters, D5 note).

**Revised order**
1. D1 freeze (after ziad says yes); A3 live test now; one stats_log change for C3 per-stage timing + C4 counts; A1/A2 shared mic check.
2. B3 phrase tests (CI).
3. C1: stable tag, auto-rollback on crash loop, systemd/hardware watchdog (replaces D3), no apt upgrade, memory backup.
4. C2 WAV tests, local only.
5. B1 persona prompt.
6. After 30 days: C4 → D2 deletes. B2 only when touching those files.
