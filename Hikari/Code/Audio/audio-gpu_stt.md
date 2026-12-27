---
type: code
area: audio
path: audio/gpu_stt.py
summary: "English hearing on the PC's NVIDIA GPU (Whisper large-v3-turbo), for the PC and the room hub; cloud is the backup"
aliases: [gpu_stt.py]
tags: [code, audio]
updated: 2026-12-27
---
# audio/gpu_stt.py

Whisper large-v3-turbo on the RTX 5060 (`int8_float16`). [[audio-stt]] asks it first; the hub's clips come through `POST /stt` ([[room_hub]], `PC.stt` in [[hub-nano_hub]]).

- `hear(audio, prompt, language)` -> `Heard(text, language, sure)`, or None = ask the cloud. `sure=False`: Arabic or maybe Arabic, which goes to Groq/Cohere; its text is used only when they can't answer.
- Loaded in the background by [[main]] (`start()`), only with 1.8 GB of video memory free; looks again every 5 min. Slower than 4 s or an error: drops the model (memory back) and rests 5 min.
- Hub: name spots go there too, in any language. If the PC can't hear, it isn't asked for 60 s (10 min if it's too old to know `/stt`).
- Needs once: `python3.13 -m pip install nvidia-cublas-cu12 "nvidia-cudnn-cu12>=9,<10"` (done on his PC Dec 27). Model ~1.6 GB. Off: `GPU_STT = False`.

Measured Dec 27 (synthetic voices, not his): 0.7-0.8 s a sentence, 1.2 GB video memory, 13-22 s to load; from Nano B over the network 0.65-1.2 s. Local `small` on the CPU took 2.4 s and misheard "wall mode" and "multimeter". `float16` was no more accurate for 2.2 GB.

Tests: tests/test_gpu_stt.py (conftest keeps the real GPU out of tests).

Part of [[Audio MOC]]
