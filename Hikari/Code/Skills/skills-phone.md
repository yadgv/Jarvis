---
type: code
area: skills
path: skills/phone.py
summary: "Reaching him on his phone when he's away from the PC"
aliases: [phone.py]
tags: [code, skills]
updated: 2026-12-17
---
# skills/phone.py

Reaching him on his phone when he's away from the PC.

## Docstring (more)
- A background job finishes (or fails) while he's away: a Telegram message.
- A job reaches a risky step ("CONFIRM: send the email?") while he's away: a
  Telegram message with Approve / Deny buttons; the job waits for his tap.
  Optionally his phone also rings first (CallMeBot's free Telegram call, if
  CALLMEBOT_USER is set), so he doesn't miss it.
Needs the Telegram bot set up (telegram_bot.py).

## Public names
- `away`
- `ready`
- `notify`
- `ring`
- `confirm`
- `status`
- `test_phone`
- `send_to_phone`

## Uses
`skills`

## Tests
`tests/test_phone_and_fixes.py`

## Lines
220

Part of [[Skills]]
- Dec 11 log: "send this link to my phone" uses a link he copied when none is on screen (it had sent the page title).

- Dec 17: "send them / the deals / the links to my phone" right after a deal search sends the real deal links (the model had invented example.com-style URLs).
