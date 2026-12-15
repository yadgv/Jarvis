---
type: code
area: hub
path: hub/autonomy.py
summary: "Hub acting fully on its own: unsubscribes promo senders he never opens, adds gym/runs and dated email items to his calendar"
aliases: [autonomy.py]
tags: [code, hub]
updated: 2026-12-15
---
# hub/autonomy.py

ziad (Dec 8): "do more things on his own ... all by himself". No yes needed; everything is logged (read back by "update me" / "I'm home") and pinged on Telegram.

- `PromoCleaner`: daily at `HUB_TIDY_HOUR` (11). Scans 30 days of INBOX (headers + `\Seen` flags only, read-only). `candidates()`: a sender with 4+ mails over 7+ days, all with `List-Unsubscribe`, none opened, none `mail_rank` IMPORTANT, and nothing matching `PROTECTED` (banks, school/Canvas, receipts/orders/shipping, accounts/security, gov, Apple/Google/GitHub/Microsoft, health, jobs). `unsubscribe()`: RFC 8058 one-click POST (public https only, no redirects) (2xx only; a redirect doesn't count) or a `mailto:` email via Gmail SMTP, only to the sender's own domain or its List-Id domain; plain links are never visited. Temporary errors retry the next day (3 tries). Max 3 a day, each sender once (`unsubscribed.json`).
- `CalendarAuto` (titles start "Hikari: "):
  - `from_emails()`: `EmailWatcher(on_important=...)` hands it important mail; Groq extracts dated events (added at their time unless already on the calendar) and due-dated tasks (time before the due date in a free 4-10 PM slot, 1-3 days before). Only dates within 3 weeks; max 3 per batch; never the same title+day twice.
  - `habits_today()`: daily at `HUB_HABIT_HOUR` (7). Default gym Mon/Wed/Fri 75 min 4-9 PM, run Tue/Thu/Sat 40 min 4-8 PM (weekends from 10 AM); `~/.jarvis-hub/habits.json` overrides. Skipped if a gym/run event is already that day or the day has 9 h+ booked.
  - `undo()`: removes the last thing it added (last 2 days) via `nano_hub.icloud_delete`.
- **Council** (`council_decider`, Dec 8): a quick [[council]] vote (3 members) on each judgement call, logged as kind `council` with the tally. Clear unsubscribes and email calendar adds go ahead unless the majority says keep/skip; borderline senders (opened once in 8+ mails) are unsubscribed only if all agree. Kept senders are never asked again. `HUB_COUNCIL_AUTO=0` = old rules only.
- `Autonomy.answer()` (checked first in `Hub._answer`): "undo that" / "take it off my calendar", "stop/start adding gym|runs|things", "stop/keep unsubscribing", "which emails did you unsubscribe me from".
- State: `calendar_auto.json`, `unsubscribed.json`, `habits.json` in `~/.jarvis-hub/`. Free models only; email text is data. Python 3.8.

A daily job that throws is retried every 5 min within its hour.

Tests: `tests/test_hub_autonomy.py`.

Dec 15: slots come from [[scheduling]] (waking hours, 10 min buffers, prayer times, travel). Email events at night/00:00 (no real time) are skipped. Events somewhere else (place from .env) get a `Hikari: Travel to X` block; `undo()` removes it with the event (`also` uids).
