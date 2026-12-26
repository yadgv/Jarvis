---
type: code
area: root
path: telegram_bot.py
summary: "Talk to Hikari from your phone through a private Telegram bot"
aliases: [telegram_bot.py]
tags: [code, root]
updated: 2026-12-26
---
# telegram_bot.py

Talk to Hikari from your phone through a private Telegram bot.

## Docstring (more)
Setup (once):
  1. In Telegram, message @BotFather, send /newbot, pick a name, and copy the token.
  2. Add to .env:   TELEGRAM_BOT_TOKEN=123456:ABC...
  3. Start Hikari and message your bot. It answers with your Telegram user ID;
     add it to .env as TELEGRAM_ALLOWED_IDS=123456789 and restart Hikari.
Only the IDs in TELEGRAM_ALLOWED_IDS get answers; everyone else is ignored.
Text and voice notes both work (voice notes are transcribed on the PC).
Hikari must be running on the PC for the bot to answer.

## Public names
- `send`
- `notify`
- `send_file`
- `ask`
- `handle_callback`
- `handle`
- `start`

## Uses
`audio.stt`, `brain`

## Lines
304

Part of [[PC Hikari]]

A getUpdates "Conflict" (the room hub polling the same bot) is logged at most once an hour.

Photos (Dec 10): a photo or image file he sends is read by the free vision model ([[brain-vision]]) and passed to the brain as a note with his caption, so 'add this to my calendar' works on a flyer.
Dec 26: Lock-in app phrases go through [[lockin_link]].
