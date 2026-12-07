---
type: log
tags: [handoff, ai]
summary: "Current task baton between Claude and Gemini; read first, update when you stop"
updated: 2026-12-07
---
# Handoff

Overwrite this when you stop working. Keep it short.

- **Agent:** Claude
- **Task:** Dec 7: better voice recognition. PC: Groq `whisper-large-v3` first (was local `small`), local Whisper fallback, `STT_ENGINE=local` to keep it local. Hub: turbo -> large-v3. Arabic: Cohere's free Arabic model when `COHERE_API_KEY` is set (PC + hub).
- **Branch / PR:** claude/project-thread-y8l3x2
- **Next:** ziad: optional free Cohere key in `.env` (Arabic), update PC + hub. Check logs for `[stt] ... (cloud)` and Groq 429s. Earlier: #246-#248 hub/PC updates, `hub/PHONE.md` step 5, re-run install_nano.sh.
- **Watch out:** 7 tests fail in the cloud container on main too (calendar/canvas/pdf deps). Gemini/Jules PRs: don't auto-merge; Claude reviews.
