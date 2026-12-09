---
type: code
area: skills
path: skills/mind_tools.py
summary: "PC side of Hikari's mind: tools mind_note/mind_task/mind_search/mind_task_done/mind_status, Ollama-first thinker, prompt recall, journal"
aliases: [mind_tools.py]
tags: [code, skills, memory]
updated: 2026-12-09
---
# skills/mind_tools.py

PC glue for [[mind]]. `get()` makes the mind in `memory/mind/` (imports facts.json once); `start()` runs its loop (from `main.py`).
- Model: Ollama `LOCAL_MODEL` first, then `llm.complete(free_only=True)`; never Claude.
- Embeddings: optional `MIND_EMBED_MODEL = "nomic-embed-text"` in config.py (Ollama `/api/embed`).
- Spoken notices only 8:00-23:00 (else retried later). Primary only when no hub is paired.
- Hooks: `recall_lines` (prompt), `episode` (journal, from `brain/llm.py`), `fact_saved` (from `brain/memory.add_fact`).
- `room_hub.py` `/mind/sync` serves the hub. Off: `MIND = False` in config.py.
