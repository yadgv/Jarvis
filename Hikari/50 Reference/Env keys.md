---
type: reference
tags: [config, secrets]
summary: ".env names Hikari reads (values never stored here)"
updated: 2026-12-15
---
# Env keys

`.env` in the repo root (git-ignored), template `.env.example`, checked by `tests/test_env_example.py`. The hub reads a copy at `~/.jarvis-hub/keys.env`.

- Speech: `COHERE_API_KEY` (free, Arabic STT) `STT_ENGINE` (cloud/local)
- Free brains: `GROQ_API_KEY` `CEREBRAS_API_KEY` `GEMINI_API_KEY` `MISTRAL_API_KEY` `GITHUB_MODELS_TOKEN` `OPENROUTER_API_KEY`
- Self-upgrade from the hub: `HUB_GITHUB_TOKEN` (fine-grained, this repo, Contents + Pull requests read/write; synced to the hub), `HUB_UPGRADE_WAIT_H` (3)
- Paid (last resort): `ANTHROPIC_API_KEY`
- Calendar/school/mail: `ICLOUD_USERNAME` `ICLOUD_APP_PASSWORD` `ICLOUD_CALENDAR` `CANVAS_URL` `CANVAS_CALENDAR_FEED` `SCHOOL_FOLDER` `GMAIL_ADDRESS` `GMAIL_APP_PASSWORD`
- Phone: `TELEGRAM_BOT_TOKEN` `TELEGRAM_ALLOWED_IDS` `CALLMEBOT_USER`
- Other: `JARVIS_BROWSER` `JARVIS_PLAYLISTS` `GOVEE_API_KEY`
- Fish Audio key is hard-coded in `config.py` on purpose (see [[Decisions log]]).

Never paste key values into this vault.
- `HIKARI_DEBUG=1`: print errors best-effort code ignores ([[quiet]]). `HIKARI_TEST_AUDIO`: folder for [[audio_tests]] recordings.

Mind ([[mind]]): `MIND_DEEP_HOUR` (3, nightly deep pass), `HUB_MIND_CLOUD` (1; 0 = hub thinker uses only the helper's local model).

## Places and scheduling (Dec 15, [[scheduling]])
`HOME_ADDRESS`, `SCHOOL_ADDRESS`, `WORK_ADDRESS`, `PLACES` (Name=address; ...), `TRAVEL_MODE`, `TRAVEL_BLOCKS`, `SCHEDULE_HOURS`, `SCHEDULE_WEEKEND_HOURS`, `SCHEDULE_BUFFER_MIN`, `SCHEDULE_PRAYERS`. Sent to the hub with the free keys.
