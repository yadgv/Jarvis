---
type: code
area: skills
path: skills/email_reader.py
summary: "Read and summarise new Gmail (read-only, over IMAP)"
aliases: [email_reader.py]
tags: [code, skills]
updated: 2026-12-01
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

## Tests
`tests/test_email_reader.py`

## Lines
256

Part of [[Skills]]
