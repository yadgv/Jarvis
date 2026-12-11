---
type: code
area: hub
path: hub/hub_stt.py
summary: "Hub hearing fallbacks when Groq Whisper rests: Cloudflare Whisper, Gemini audio, local base.en; vocab hint"
aliases: [hub_stt.py]
tags: [code, hub, audio]
updated: 2026-12-11
---
# hub/hub_stt.py

Used by `transcribe()` in [[hub-nano_hub]]. Order: Groq `whisper-large-v3` → Cloudflare `whisper-large-v3-turbo` (CLOUDFLARE_API_TOKEN + CLOUDFLARE_ACCOUNT_ID, synced from the PC) → helper Nano ([[hub-helper_link]]) → Gemini audio (GEMINI_API_KEY, `HUB_GEMINI_STT_MODEL`, never for name spots) → local faster-whisper `base.en` (`HUB_LOCAL_STT_MODEL`), `tiny.en` for spots or under 350 MB free RAM.

`VOCAB` (Hikari, Nour, Govee, prayer names...) is sent as the Whisper prompt only for requests after a wake, never for name spots (a hint made Whisper invent the name from noise, Dec 8). `echoes_hint()` drops a "transcript" that is just the hint. Tests: `tests/test_hub_hearing.py`.
