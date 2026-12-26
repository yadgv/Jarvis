---
type: code
tags: [code, hub, phone]
summary: "The Lock-in app's small copy of today; answers 'what's left today?' with no model and no record"
updated: 2026-12-26
path: hub/lockin.py
area: hub
aliases: [lockin.py]
---
# hub-lockin

`hub/lockin.py`: `LockIn(folder, log, now)`. Copy in `~/.jarvis-hub/lockin.json`; no copy = nothing changes for Hikari.
- The app itself is `hub/phone_web/lockin/`, served at `/lockin/` by [[hub-phone_api]]. **Don't edit it there:** it is copied from its own project (`lock-in-app`, `npm run hub`).
- The phone keeps the main copy. `POST /lockin/sync` (phone token) sends today only: logged prayers, actions, sleep, prayer times. Never missed prayers, notes, location or earlier days.
- `POST /lockin/pc` (pairing token): `{}` = goal names and times, `{"text"}` = the reply. Used by [[lockin_link]].
- Phrases: [[lockin_words]]. Asking works; logging by voice is not built yet ("Tap it in the app").
- **Privacy:** `Hub.answer` checks `Hub.private` first, before models, chat history, stats and memory. Logs show "(Lock-in)", replies aren't kept as sound files. (Speech-to-text still hears the sentence, like any other.)
- Split hub: the copy is on the AI Nano; the camera Nano says it can't reach it instead of guessing.
- Tests: `tests/test_lockin.py`.
