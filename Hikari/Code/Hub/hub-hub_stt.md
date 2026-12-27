---
type: code
area: hub
path: hub/hub_stt.py
summary: "Hub hearing fallbacks when Groq Whisper rests: Cloudflare Whisper, Gemini audio, local base.en; vocab hint"
aliases: [hub_stt.py]
tags: [code, hub, audio]
updated: 2026-12-27
---
# hub/hub_stt.py

Dec 27: PC Hikari's GPU hears first while the PC is on ([[audio-gpu_stt]]); this order is for when it can't or it's Arabic.

Used by `transcribe()` in [[hub-nano_hub]]. Order: Groq `whisper-large-v3` → Cloudflare `whisper-large-v3-turbo` (CLOUDFLARE_API_TOKEN + CLOUDFLARE_ACCOUNT_ID, synced from the PC) → helper Nano ([[hub-helper_link]]) → Gemini audio (GEMINI_API_KEY, `HUB_GEMINI_STT_MODEL`, never for name spots) → local faster-whisper `base.en` (`HUB_LOCAL_STT_MODEL`), `tiny.en` for spots or under 350 MB free RAM.

`VOCAB` (Hikari, Nour, Govee, prayer names...) is sent as the Whisper prompt only for requests after a wake, never for name spots (a hint made Whisper invent the name from noise, Dec 8). `echoes_hint()` drops a "transcript" that is just the hint. Tests: `tests/test_hub_hearing.py`.


Dec 15: `Budget` counts the hub's Groq Whisper calls per day (`~/.jarvis-hub/stt_budget.json`, ~2000/day free). Name spots go to the helper Nano first and stop using Groq past 50% of the day; requests past 85% try Cloudflare/helper/Gemini/local first and Groq last. `ECO` (from [[hub-power_guard]]) forces tiny.en. Stats page: `groq_stt_today`.

Dec 22: name spots only use Groq's `whisper-large-v3-turbo` (its own free quota) and their own `_SPOT_BUDGET` (`stt_spot_budget.json`), so TV chatter no longer puts his requests on hold. A turbo 429 rests as long as Groq says (1-15 min).
