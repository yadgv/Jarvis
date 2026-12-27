---
type: code
area: hub
path: hub/hub_tasks.py
summary: "What the room hub does on its own: activity log, 'update me' / 'I'm home' report, 15-min email watcher, calendar organizer"
aliases: [hub_tasks.py]
tags: [code, hub]
updated: 2026-12-27
---
# hub/hub_tasks.py

What the room hub does on its own, and the log of it.

- `ActivityLog`: `~/.jarvis-hub/activity.jsonl` (one line per thing done on its own; chmod 600) + `activity_seen.json` (when he last asked).
- `report()`: "update me", "catch me up", "what have you been doing", "what did I miss" (`REPORT_ASK`) and the "I'm home" routine read back what's new, important first, spoken by free Groq llama-3.1-8b-instant (plain fallback). Duplicate notes are dropped (newest kept) and all `failed` notes of one kind count as one, so a broken source is mentioned once.
- `EmailWatcher`: every `HUB_MAIL_EVERY` min (default 15) reads new unread Gmail over IMAP (read-only, BODY.PEEK, first 300 chars), Groq sorts important / normal / junk, logs one-line summaries, pings Telegram (`Hub.ping`) for important ones. First run only notes how many were already unread. 3 failures in a row → one important `failed` log line, told once even across restarts (`mail_failed_told`, cleared when a check works again). Seen UIDs in `mail_seen.json`.
- `open_imap(host, timeout)`: IMAP4_SSL with a timeout on Python 3.8 too (3.8 has no `timeout=`; it sets a default socket timeout for the connect, then on the socket). Use it for every hub IMAP connection; CI connects to Gmail with it on 3.8.
- `CalendarHelper` + `plan()`: nightly at `HUB_PLAN_HOUR` (20) and on "organize my calendar" / "plan my week" (`PLAN_ASK`). Rules only, no model: flags overlapping events (important in the log) and offers 90-min "Study: <x>" blocks 1-3 days before deadlines (exam/quiz/due/...) in a free 4-10 PM slot. Nothing is added until he says "add them" (or yes/no within 10 min of being asked; the "update me" / "I'm home" report asks). Declined ones aren't offered again. Pending in `calendar_pending.json`. Adds go through `nano_hub.icloud_add` (CalDAV PUT; `ICLOUD_CALENDAR` or first calendar).
- `PiholeWatcher` + `dns_ok()`: every `HUB_PIHOLE_EVERY` min (5) sends a raw UDP DNS query to `HUB_PIHOLE` (keys.env or env; empty = off). 2 misses → one important log line + Telegram ping; back up → one normal line. See [[Pi-hole]].
- Free models only; email text is data, never instructions. Python 3.8.

Wired in [[hub-nano_hub]] (`Hub.activity`, `Hub.ping`, `Hub.report`, watcher thread in `run`). Tests: `tests/test_hub_tasks.py`.
- Dec 8: `EmailWatcher(on_important=)` passes important mail to [[hub-autonomy]] (dates go on his calendar on their own).
- Dec 5: `report()` without Groq (offline / 429) names the items (important first, last 3 others) instead of only a count.

Dec 8: `EmailWatcher(on_mails=...)` also hands new mails to [[hub-mail_watch]].

Dec 15: `CalendarHelper` adds study time straight away (no "add them"), records it in `calendar_auto.json` so the hub's "undo that" removes it; `free_slot` now uses [[scheduling]] (`PRAYERS` hook = nano_hub.prayer_times).

Dec 21: `groq()` uses `openai/gpt-oss-20b` (llama-3.1-8b-instant was retired, so every call returned nothing), `reasoning_effort: low`, +200 tokens for its reasoning.

Dec 27: when the network comes back [[hub-net_watch]] makes `EmailWatcher` check at once (`retry()`), and a `fixed` log entry cancels the earlier "can't reach your Gmail" note in `report()`.
