---
type: code
area: hub
path: hub/hub_tasks.py
summary: "What the room hub does on its own: activity log, 'update me' / 'I'm home' report, 15-min email watcher, weekly ideas for itself"
aliases: [hub_tasks.py]
tags: [code, hub]
updated: 2026-12-02
---
# hub/hub_tasks.py

What the room hub does on its own, and the log of it.

- `ActivityLog`: `~/.jarvis-hub/activity.jsonl` (one line per thing done on its own; chmod 600) + `activity_seen.json` (when he last asked).
- `report()`: "update me", "catch me up", "what have you been doing", "what did I miss" (`REPORT_ASK`) and the "I'm home" routine read back what's new, important first, spoken by free Groq llama-3.1-8b-instant (plain fallback).
- `EmailWatcher`: every `HUB_MAIL_EVERY` min (default 15) reads new unread Gmail over IMAP (read-only, BODY.PEEK, first 300 chars), Groq sorts important / normal / junk, logs one-line summaries, pings Telegram (`Hub.ping`) for important ones. First run only notes how many were already unread. 3 failures in a row → one important log line. Seen UIDs in `mail_seen.json`.
- `IdeaBox`: Sundays 7 PM (or "any ideas for yourself", "how can I improve you": `IDEAS_ASK`) free Groq (`groq/compound-mini` with web search, then llama-3.3-70b) suggests 3-5 additions from the week's requests (hub + PC; hub marks `failed` replies via `FAILED`). Sent to Telegram, the activity log, and the PC (`POST /ideas` → `room_hub.save_ideas` → [[Suggestions]]). Kept in `ideas_pending.md` while the PC is off.
- Free models only; email text is data, never instructions. Python 3.8.

Wired in [[hub-nano_hub]] (`Hub.activity`, `Hub.ping`, `Hub.report`, watcher thread in `run`). Tests: `tests/test_hub_tasks.py`.
