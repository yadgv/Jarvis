---
type: note
tags: [architecture, llm, decision]
summary: "Order: Groq (free) → other free providers → local Ollama `llama3.2:3b` for easy stuff → Claude last."
updated: 2026-12-08
---
# LLM routing

Order: Groq (free) → other free providers → local Ollama `llama3.2:3b` for easy stuff → Claude last.
Hikari must ask before any paid Claude call. See [[Cost first]].
Council of AIs ([[council]]): when he asks or says yes to Hikari's offer, and for the hub's own judgement calls ([[hub-autonomy]]); free members, Claude chairs only on "with Claude".
Code: `brain/llm.py`, `brain/providers.py`, `brain/paid.py`, `brain/local_llm.py`.
