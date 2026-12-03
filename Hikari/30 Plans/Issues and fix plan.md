---
type: plan
tags: [plan, issues]
summary: "Every issue from the Dec 3 code + ideas critiques and Known issues, each with a fix plan, effort and priority"
updated: 2026-12-03
---
# Issues and fix plan

Sources: Dec 3 cold code critique, Dec 3 cold ideas critique, [[Known issues]].
Effort: S = under an hour, M = a session, L = several sessions. Priority: P1 = do next, P2 = soon, P3 = later or maybe.
Theme: **make what exists reliable before adding more.**

## A. Reliability (open bugs)

| # | Issue | Fix plan | Effort | Pri |
|---|---|---|---|---|
| A1 | Hub goes deaf (Whisper hears only "you"/".") ([[hub-nano_hub]]) | Hub already unmutes + sets 100% at start. Add a self-check every 10 min: if 5 recordings in a row are near-silent, log it, re-run the unmute and say "my mic seems off" once. ziad confirms on the Nano. | S | P1 |
| A2 | PC mic reads pure silence / MME 'no driver' ([[audio-recorder]]) | `check_mic` switches mics. Add the same rolling silence check at runtime (not just startup), and a one-line tip about Windows mic privacy. | S | P1 |
| A3 | Hub follow-up window + talking-to-me check untested | ziad does a 2-min test (back-and-forth, someone talking nearby). Record it (see C2) so it becomes a regression test. | S | P1 |
| A4 | Persona v2 not checked live | ziad says yes/no after a day of use. Folds into B1 (one persona). | S | P2 |
| A5 | Screen tasks stall waiting for paid-call approval | Keep asking (rule), but ask once per task, show it on the orb + phone, and time out to "I'll skip that" after 60 s. | S | P2 |
| A6 | ~100 silent `except: pass` left (worst fixed #213) | Replace with a tiny `quiet(tag)` helper that logs at debug level, file by file when touched. Never a big-bang change. | M | P3 |
| A7 | GitHub Actions sometimes never starts on a PR | Documented workaround (check `actions/runs?head_sha=`, push a real commit). Nothing more. | S | P3 |
| A8 | Phone web app icon is SVG (iOS needs PNG) | Add a 180px PNG apple-touch-icon. Good Gemini task. | S | P3 |
| A9 | Govee needs `GOVEE_API_KEY`; Nano Bluetooth can't scan; OneDrive Errno 2 | ziad's side (key, Controlled Folder Access). Bluetooth: drop unless a BT device is needed. | S | P3 |

## B. Architecture

| # | Issue | Fix plan | Effort | Pri |
|---|---|---|---|---|
| B1 | Two brains: PC and hub have separate prompts/persona, fixes made twice | One shared `persona/` (prompt text, quick-command patterns, replies) as plain data files both read. Hub stays 3.8 + stdlib, so share data, not code. Move one piece per PR, starting with the persona prompt. | L | P1 |
| B2 | `brain/llm.py` (~1.1k lines) and `hub/nano_hub.py` (~1.6k) are huge and duplicate logic | After B1: split llm.py into routing / tool loop / history; split nano_hub into audio loop / commands / PC bridge. Pure moves, tests unchanged. | L | P2 |
| B3 | Tool picking relies on ~40 hand-tuned text patterns | Freeze new patterns. Keep only fast, cheap ones (lights, volume, timers); send the rest to the model's tool call. Add a test file of ~100 real phrases → expected tool, so changes can't silently break picks. | M | P2 |
| B4 | Unpinned libs | Done: next-major caps (#213). Raise a cap only after testing. | - | done |
| B5 | pytest overwrote real conversation history | Done: temp memory dir in conftest (#213). | - | done |

## C. Process and testing

| # | Issue | Fix plan | Effort | Pri |
|---|---|---|---|---|
| C1 | Auto-merge + auto-update ships unreviewed code (incl. Gemini PRs) to PC and Nano | Keep auto-merge for Claude PRs. Gemini/Jules PRs need a Claude review comment before merge. Nano 3 AM update pulls only a `stable` tag (moved after a day on the PC with no new errors in the log review); add "Hikari, roll back" to the previous tag. | M | P1 |
| C2 | No recorded-audio end-to-end tests | Save 20-30 short WAVs (wake, commands, Arabic, background talk, silence). A test feeds them through wake → STT → tool pick with fakes for TTS/LLM and checks the result. Runs in CI on the PC side. | M | P1 |
| C3 | No latency target | Target: wake word → first audio < 1.5 s (PC and hub). Log the timing on every turn to stats_log; Stats page shows p50/p90. Regressions show in the daily log review. | S | P1 |
| C4 | No usage-based pruning | Count tool calls per skill in stats_log. After 30 days, list skills used 0-1 times; ziad decides cut/keep (see D3). | S | P2 |
| C5 | Weekly self-suggest feeds feature creep | Change it to suggest fixes only (from the log review + Known issues), not new features, until section A is clear. | S | P2 |

## D. Scope

| # | Issue | Fix plan | Effort | Pri |
|---|---|---|---|---|
| D1 | Growing wider than reliable (61 skill files, ~42k lines) while Known issues stay open | Feature freeze: no new skills until A1-A3, C2, C3 are done. New ideas go to [[Inbox]]. | S | P1 |
| D2 | Overbuilt skill groups | Merge, one group per PR, keeping tool names as aliases: (1) screen + sight; (2) computer, ui_automation, quick_actions, pc_control, pointer, browser_bridge → `pc` + `pointer`; (3) whiteboard, diagram, visuals, hud, hudwin → `visuals`; (4) reminders, timers, jobs, sticky, suggestions → `reminders`; (5) three phone channels → web app + Telegram (drop the third if unused). Do this after C4 data, so unused ones are deleted instead of merged. | L | P2 |
| D3 | Pi 3 watchdog | Drop: the Nano runs systemd restart already. | S | P3 |
| D4 | Two names + four wake words → false triggers; Arabic Whisper weak on the Nano | Measure first: count false wakes per day per word for a week. Drop the worst two (likely the bare names, keep "Hey Nour"/"Hey Hikari"). Arabic STT goes to the PC when on; on the hub, Arabic requests use a cloud STT or say "ask me on the PC". | M | P2 |
| D5 | Projector phases 3-4 are research on a 2GB Nano | Already on hold. Keep phases 1-2 only; mark 3-4 as "maybe" in [[Projector and camera]]. | S | P3 |

## Order
1. D1 freeze, C3 latency logging, A1/A2 silence checks (S each).
2. C2 recorded-audio tests, then A3 using them.
3. C1 stable tag + Gemini review rule.
4. B1 shared persona, then B3 phrase tests.
5. C4 usage data → D2 merges/cuts → B2 file splits.

## Critique
A second thread will critique this plan and add suggestions below.
