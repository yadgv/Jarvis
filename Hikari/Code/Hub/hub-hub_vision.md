---
type: code
area: hub
path: hub/hub_vision.py
summary: "Free vision on the hub (Gemini, then Groq) for the phone camera page's what's this / read it"
aliases: [hub_vision.py]
tags: [code, hub, camera, phone]
updated: 2026-12-22
---
# hub/hub_vision.py

`look(jpeg, question, keys)`: asks [[camera]]'s `free_look` (Gemini, Groq, GitHub Models; the next one when one is slow) with the hub's own prompt. Returns a sentence either way. `HUB_GEMINI_VISION_MODEL` / `HUB_GROQ_VISION_MODEL` change the models. Picture sent once, never saved.
Used by [[hub-nano_hub]] `_camera_ask` for `POST /camera/ask` in [[hub-phone_api]], so "what's this?" works with the PC off. Tests: tests/test_hub_vision.py.
