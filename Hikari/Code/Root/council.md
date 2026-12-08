---
type: code
area: root
path: council.py
summary: "Council of AIs: free models answer alone, rank each other anonymously, a chairman gives one verdict + dissent"
aliases: [council.py]
tags: [code, root, brain]
updated: 2026-12-08
---
# council.py

Shared by PC ([[skills-council]]) and hub ([[hub-nano_hub]] `Hub.council`). Python 3.8, needs only `requests`.

1. **Opinions** (parallel, 30 s): each member answers alone; `PICK:` and `CONFIDENCE:` lines.
2. **Review** (only with 3+ answers): each member ranks the *other* answers, shuffled, as "Adviser A/B/C", no model names; Borda score 0-1.
3. **Chair**: Claude only when he says "with Claude" (PC: Claude Code on his plan, else API; hub: [[hub-hub_claude]], counts toward the 60/month cap). Otherwise the top-ranked free member. If every chair fails, the top answer stands.

Members (`TABLE`): one strong model per provider with a key (Groq gpt-oss-120b, Cerebras Qwen 235B, Gemini Flash, Mistral Medium, GitHub gpt-4.1-mini, NVIDIA Nemotron/Llama, Z.ai GLM Flash, Cohere Command A, OpenRouter Llama free), max `COUNCIL_MEMBERS` (5). Keys: [[Free AI keys]]. Fewer than 3 providers: the best model is asked again at temperature 0.9/1.1 (Self-MoA). Small/lite and local Ollama models stay out.

**Deciding on his own** (`vote`): opinions only, no review/chair. A non-default option wins only with > `need` of the votes (need=1.0 = everyone) and 2+ votes; else the safe default. Used by [[hub-autonomy]].
**Offering**: `OFFER_HINT` is in the PC and hub prompts ("Want me to ask the council?" on real decisions); `offered(reply)` + `is_yes(text)` run it on his yes (PC `brain/llm.py`, hub `Hub._answer`).

Public: `wants`, `vote`, `offered`, `is_yes`,, `wants_claude`, `question_of`, `members_from_keys`, `convene` (never raises) -> dict with `spoken`, `verdict`, `why`, `dissent`, `votes`, `members`; `spoken`, `detail`, `save`.

Logs: PC `memory/council.jsonl`, hub `~/.jarvis-hub/council.jsonl` (newest 200).
Tests: `tests/test_council.py`.
