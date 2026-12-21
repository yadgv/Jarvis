---
type: note
tags: [architecture, llm, decision]
summary: "Order: Groq (free) → other free providers → local Ollama `llama3.2:3b` for easy stuff → Claude last."
updated: 2026-12-21
---
# LLM routing

Order: Groq (free) → other free providers → local Ollama `llama3.2:3b` for easy stuff → Claude last.
Hikari must ask before any paid Claude call. See [[Cost first]].
Council of AIs ([[council]]): when he asks or says yes to Hikari's offer, and for the hub's own judgement calls ([[hub-autonomy]]); free members, Claude chairs only on "with Claude".
Dec 21: the PC's local server (Ollama 11434 / LM Studio 1234) is found by `local_llm.detect()` with whatever chat model it has (`LOCAL_MODEL = "qwen3.5:9b"` preferred, `"off"` = never). It answers easy turns and is a full tools brain `local` in BRAIN_ORDER after Gemini; `LOCAL_FIRST = True` puts it first. Server off = cloud as before. The hub uses it through the PC (it sends requests to PC Hikari while the PC is on).
Dec 21 (later): Ollama's default 4k context is too small for Hikari's prompt + tools (400 error), so the PC has `hikari-qwen3.5` = qwen3.5:9b with `PARAMETER num_ctx 8192` (`ollama create hikari-qwen3.5 -f Modelfile`). `pick()` prefers any `hikari-*` model; requests send `reasoning_effort: none` (Qwen thinks by default and blew the 30 s timeout). Measured on the RTX 5060 laptop: 4–6 s warm, ~23 s cold. It answered the weather without calling get_weather (made it up), so it stays a fallback after the cloud brains.
Code: `brain/llm.py`, `brain/providers.py`, `brain/paid.py`, `brain/local_llm.py`.
Flaky/slow free models move behind steady ones for 30 min ([[brain-providers]] `penalty`). Live-fact questions search first ([[brain-fresh]]); multi-job requests get a step list + 3 more tool rounds ([[brain-planner]]).
