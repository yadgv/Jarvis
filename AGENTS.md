# Working on Hikari (any agent: Gemini, Jules, Codex)

Same rules as `CLAUDE.md`. Claude and Gemini both work on this repo.

1. Read `Hikari/AI Start Here.md` (Obsidian vault) first, then `Hikari/30 Plans/Handoff.md`. Use the vault to find which files a change affects; read only those, not the whole repo.
2. Pick tasks meant for Gemini in `Hikari/30 Plans/Claude and Gemini.md`.
3. Work on your own branch (`gemini/<topic>`) and open a PR, but do **not** turn on auto-merge: Claude reviews Gemini/Jules PRs and merges them (Dec 3 rule). Never push to a branch the other agent is using.
4. After a change, update the vault: the touched code note (`Hikari/Code/...`), the maps (Skills, Brain, Audio, Hub), `Hikari/40 Decisions/Decisions log.md`, `Hikari/40 Decisions/Known issues.md`, the `updated` date, and `Handoff.md`.
5. Keep the hard-coded Fish key and iCloud link; don't flag them. Hub code stays Python 3.8 compatible.
6. Feature freeze (Dec 3): no new skills until the P1 reliability items in `Hikari/30 Plans/Issues and fix plan.md` are done. Fixes to existing skills are fine; new ideas go to `Hikari/00 Inbox`.
