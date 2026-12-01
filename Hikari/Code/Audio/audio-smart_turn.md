---
type: code
area: audio
path: audio/smart_turn.py
summary: "Smart Turn: has he finished talking, or is he just pausing to think?"
aliases: [smart_turn.py]
tags: [code, audio]
updated: 2026-12-01
---
# audio/smart_turn.py

Smart Turn: has he finished talking, or is he just pausing to think?

## Docstring (more)
Uses the Smart Turn v3 model by Daily (github.com/pipecat-ai/smart-turn,
BSD 2-Clause, Copyright (c) 2024-2025 Daily). predict() below follows their
inference.py; Whisper's log-mel features come from faster-whisper (already
installed for speech-to-text) instead of the transformers library.

The model (~8 MB) is downloaded once to memory/. If anything is missing,
is_finished() returns None and the recorder falls back to plain silence.

## Public names
- `load`
- `predict`
- `is_finished`

## Lines
109

Part of [[Audio MOC]]
