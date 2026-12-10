---
type: code
area: hub
path: hub/email_tasks.py
summary: "Email Hikari a job (Muse's own-address parity): his own mail with subject 'Hikari: ...'/'Nour ...' or to you+hikari@ is answered, reply on Telegram; forged mail refused"
aliases: [email_tasks.py]
tags: [code, hub]
updated: 2026-12-10
---
# hub/email_tasks.py

Emails he sends Hikari: from his own GMAIL_ADDRESS, subject starting "Hikari"/"Nour" (Fwd: allowed) or sent to `you+hikari@gmail.com`. Authentication-Results with spf/dkim/dmarc=fail is refused. The normal brain answers (`answer(text, "email")`, same hard limits), the reply goes to Telegram. Wired into `hub_tasks.EmailWatcher.on_mails` in [[hub-nano_hub]]. Python 3.8, stdlib.

## Public names
- `request_of`, `EmailTasks`

Part of [[Hub code MOC]]
