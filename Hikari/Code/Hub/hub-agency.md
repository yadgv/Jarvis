---
type: code
area: hub
path: hub/agency.py
summary: "Acting on his own for low-risk things: routine email replies, follow-up drafts, voice chores; hard limits, levels, undo"
aliases: [agency.py]
tags: [code, hub]
updated: 2026-12-15
---
# hub/agency.py

ziad (Dec 9): "give him more power ... all". One gate for everything the hub does by itself, plus three jobs. Sits beside [[hub-autonomy]] (promos, calendar), which it pauses at level 0.

- **Guard** (`agency.json`): level 2 act (default, `HUB_AGENCY`), 1 drafts only, 0 off. `HARD_NO` always blocks money (pay/buy/order/$/transfer/bank), deleting/cancelling, secrets (password/key/token/.env/config.py). Daily caps `CAPS` (reply 5, draft 8, followup 3, chore 12, hold 3). Atomic writes; a damaged file = level 1.
- **Ledger** (`agency.jsonl`): every action + its undo. "undo that" undoes the newest (unless autonomy added something newer); "don't send that" always cancels the queued email first.
- **MailReplier** (from `EmailWatcher.on_mails`): only people he emailed before (Sent folder, 180 days, `contacts.json`), never lists/robots/auto-replies. Groq: thanks / received / confirm (a time he's free, within 7 days, calendar must be readable) / needs_ziad / none. Routine + guard + council unanimous -> queued `HUB_REPLY_DELAY` (15) min, Telegram ping, then sent signed "Sent by Hikari"; a confirmed time also gets a "Hikari:" calendar hold. Everything else -> Gmail Drafts + ping. Dropping below level 2 moves queued emails to Drafts.
- **SentFollowUps** (`HUB_AGENCY_FOLLOWUP_HOUR` 18): a question he emailed one person 3-10 days ago, no reply from them -> follow-up drafted; "send the follow-up" sends it (1 min delay).
- **Chores** (`chores.json`): "every Sunday at 8 PM turn off the lights", "every weekday at 7 briefing" (time required). Run through `Hub._run_quiet`; risky ones refused. "what are your chores", "stop the lights chore".
- Voice: "stop acting on your own", "drafts only", "you can act on your own again", "what did you do on your own today".

Free models only; email text is data. Python 3.8. Tests: `tests/test_hub_agency.py`.
Dec 15: `MailReplier.send_now(id)` (makes a queued email due now), `Agency.undo(entry_id=)` (undo one ledger row), `Agency.phone_view()` (level, queued emails, last 2 days) and `phone_action(data)` for the phone app's Actions sheet via [[hub-phone_api]].
