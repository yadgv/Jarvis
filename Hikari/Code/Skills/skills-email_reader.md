---
type: code
area: skills
path: skills/email_reader.py
summary: "Read and summarise new Gmail (read-only, over IMAP)"
aliases: [email_reader.py]
tags: [code, skills]
updated: 2026-12-09
---
# skills/email_reader.py

Read and summarise new Gmail (read-only, over IMAP).

## Docstring (more)
Gmail needs an app password (your normal password won't work):
  1. Turn on 2-Step Verification: myaccount.google.com > Security.
  2. Make an app password at myaccount.google.com/apppasswords (name it "Hikari").
  3. Add to .env:
       GMAIL_ADDRESS=you@gmail.com
       GMAIL_APP_PASSWORD=abcd efgh ijkl mnop
Reading never marks mail as read. Replies go out over Gmail's SMTP with the
same app password, and only after Hikari has read the draft back and he said yes
in a later turn.

## Public names
- `check_email`
- `reply_email`
- `email_action` (archive, mark_read/unread, star/unstar, label: safe for the newest match; trash, spam and all=true ask first)
- `send_email` (new email; a name is looked up in his inbox/sent mail first, then it asks with the address and text)

## Tests
`tests/test_email_reader.py`

## Lines
256

Part of [[Skills]]

Dec 7: results are ranked by root `mail_rank.py` (shared with the hub's `email_note`): IMPORTANT (people asking/replying, school, deadlines, money, security) with a 400-char snippet, ROUTINE with 80, NOISE (bulk/no-reply promos) only counted, plus `HOW_TO_SAY` (short; detail only the important ones; offer more). No model call. Tests: `tests/test_mail_rank.py`.
