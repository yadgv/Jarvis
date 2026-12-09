---
type: note
tags: [architecture, memory, brain]
summary: "Why Hikari's long-term memory is linked markdown notes + a background thinker, and how setup works"
updated: 2026-12-09
---
# Hikari's mind

ziad, Dec 9: a brain-like memory where he stores ideas, runs tasks in the background for a while, and a local model keeps going through it to check everything is going well. Code: [[mind]], [[skills-mind_tools]].

**Picked** (fits a Nano 2GB, free/local only):
- Notes like A-MEM (Zettelkasten): each memory is a note with links that the thinker adds; related notes come up together.
- Episodic -> semantic: every exchange goes into a daily journal; the thinker turns past days into facts, ideas and todos.
- Sleep-time passes like Letta: the slow model works while he's away (30-min light pass, 3 AM deep pass), never in the reply path.
- Search without a model (rare words + links + recency); embeddings only where cheap (PC Ollama, optional).
- **Not picked**: a vector DB (too heavy for the Nano), cloud memory services (cost, privacy), reusing the dev vault `Hikari/` (that's for code; his mind is its own vault).

**Where the model runs**: hub = helper Nano's llama.cpp (Gemma 3 1B, `/mind` endpoint) first, then free cloud brains (`HUB_MIND_CLOUD=0` = local only). PC = Ollama, then free brains. Never Claude.

**Setup for ziad**
1. Update PC and hub (normal update). Nothing to install; the mind starts on its own.
2. Optional: open `memory/mind` in Obsidian (Open folder as vault) to read/edit his notes; edits are picked up within 30 min.
3. Optional: `ollama pull nomic-embed-text` and `MIND_EMBED_MODEL = "nomic-embed-text"` in config.py for meaning-based search on the PC.
4. Helper Nano: it updates itself; the `/mind` endpoint needs the new helper_node.py.
