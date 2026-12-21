---
type: code
area: hub
path: hub/hub_vision.py
summary: "Free vision on the hub (Gemini, then Groq) for the phone camera page's what's this / read it"
aliases: [hub_vision.py]
tags: [code, hub, camera, phone]
updated: 2026-12-21
---
# hub/hub_vision.py

`look(jpeg, question, keys)`: Gemini free tier (`GEMINI_API_KEY`, model `HUB_GEMINI_VISION_MODEL`, default `gemini-flash-latest`) then Groq (`GROQ_API_KEY`, `HUB_GROQ_VISION_MODEL`, default `qwen/qwen3.8-27b` since Dec 21; llama-4-scout was retired). Returns a sentence either way. Picture sent once, never saved.
Used by [[hub-nano_hub]] `_camera_ask` for `POST /camera/ask` in [[hub-phone_api]], so "what's this?" works with the PC off. Tests: tests/test_hub_vision.py. See [[camera]].
