---
type: code
area: hub
path: hub/mail_watch.py
summary: "Bills, deadlines and packages picked out of new Gmail by plain patterns; reminders the evening before/morning of, package out-for-delivery/delivered nudges"
aliases: [mail_watch.py]
tags: [code, hub, email, proactive]
updated: 2026-12-08
---
# hub/mail_watch.py

Fed by [[hub-hub_tasks]] `EmailWatcher(on_mails=...)` with each new email (sender, subject, first lines). No model: regex only, email text is data.

- `extract()`: bill (bill/statement/amount due/invoice + amount or date), deadline (due by/expires/renew by/last day + a future date), package (shipped / out for delivery / delivered, "arriving <day>"). Promo subjects skipped.
- `MailWatch` keeps items in `~/.jarvis-hub/mail_watch.json`; a newer email about the same package/bill replaces the old one.
- `tick(now, nudger)` (a [[hub-proactive]] Planner extra job): bills/deadlines the evening before (from 6 PM) and that morning (from 9 AM); packages "out for delivery"/"delivered" right away (once). Delivered packages drop after 3 days.
- `answer()`: "what bills do I have / what's due", "where are my packages", "I paid the Rogers bill" (crosses it off).

Tests: `tests/test_hub_mail_watch.py`.
