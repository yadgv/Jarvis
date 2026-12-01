---
type: code
area: root
path: train_my_voice.py
summary: "Teach the 'Hey Jarvis' wake word your voice, so he ignores other people (and the TV) saying it"
aliases: [train_my_voice.py]
tags: [code, root]
updated: 2026-12-01
---
# train_my_voice.py

Teach the "Hey Jarvis" wake word your voice, so he ignores other people (and the TV) saying it. Takes about 3 minutes:

## Docstring (more)
python train_my_voice.py

Needs: pip install scikit-learn scipy tqdm

It checks the built-in "Hey Jarvis" wake word (the one openWakeWord ships),
so say "Hey Jarvis" here, not "Hey Hikari": that one needs its own model
(wakewords/README.md). Calling him "Hikari" or "Nour" by name never needs this.

It records you saying "Hey Jarvis" a few times, then some ordinary talking
and room noise, and trains openWakeWord's "custom verifier" on them
(github.com/dscripka/openWakeWord, docs/custom_verifier_models.md, Apache-2.0).
The result is memory/my_voice_verifier.pkl; Hikari loads it at startup.
Delete that file to go back to waking for anyone. Run again to retrain
(for example after moving the mic or to a new room).

## Public names
- `record`
- `save`
- `main`

## Lines
109

Part of [[PC Hikari]]
