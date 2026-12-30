---
type: code
area: brain
path: brain/local_llm.py
summary: "Optional: answer easy questions with a free model running on this PC (Ollama)"
aliases: [local_llm.py]
tags: [code, brain]
updated: 2026-12-29
---
# brain/local_llm.py

Optional: answer easy questions with a free model running on this PC (Ollama).

## Docstring (more)
Idea from OpenJarvis (github.com/open-jarvis/OpenJarvis, Apache-2.0), which
routes each query to a local or cloud model by how hard it looks. The scoring
below is cut down from its learning/routing/complexity.py for spoken questions.

Easy = short, needs no tool (weather, timers, music, email, the screen...),
and no deep reasoning, e.g. "how many ounces in a pound" or "tell me a joke".
Everything else, and anything the local model isn't sure about, goes to Claude
as before. Off unless LOCAL_MODEL is set in config.py.

Setup (Windows):
  1. Install Ollama from ollama.com/download (it runs in the background).
  2. In a terminal: ollama pull llama3.2:3b     (about 2 GB)
  3. In config.py: LOCAL_MODEL = "llama3.2:3b"

## Public names
- `enabled`
- `is_easy`
- `should_use`
- `failed`
- `target`
- `handed_off`

## Lines
93

Part of [[Brain MOC]]
- Dec 7 log: gives up after `FIRST_WORD_SECONDS` (12 s) with no reply, so a cold Ollama falls through to the free cloud models (it once took 47 s).
- Dec 29: `target()` and the offline target send `reasoning_effort: none`. With thinking on, qwen3.5 hit the 12 s limit and said nothing on easy questions; off, the first word came in about 2.3 s.
