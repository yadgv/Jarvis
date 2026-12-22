---
type: index
tags: [index, ai]
summary: "Read first: rules, where to look for any task, vault conventions"
updated: 2026-12-22
---
# AI Start Here

For Claude, Gemini (or any agent) working on Hikari. Read this and [[Handoff]], then open only the notes you need.

## Rules (from ziad)
- Be brief; ziad is token-limited.
- Free models first, Claude last, and ask before any paid call. [[Cost first]]
- Keep the hard-coded Fish key and iCloud link in the repo; don't flag them.
- Feature freeze lifted (Dec 8, ziad): new features are fine again.
- Self-upgrade PRs (`hikari/upgrade-*`, made by Claude Code on his PC/hub) auto-merge after Hikari's gate + CI; see [[skills-self_upgrade]].
- PRs: Claude PRs auto-merge once CI is green. Gemini/Jules PRs don't turn on auto-merge; Claude reviews and merges them. CI must pass on Windows + Ubuntu + hub py3.8.
- Merging: right after opening a PR, turn on GitHub auto-merge (squash), then finish. Don't wait for CI or re-check it yourself.
  - gh CLI (PC, Gemini): `gh pr merge <n> --auto --squash`
  - Claude cloud (no `gh pr`): `gh api -X PUT repos/yadgv/Jarvis/pulls/<n>/ccr/auto_merge -f merge_method=squash`
  - If auto-merge is refused: one background shell wait (`gh pr checks <n> --watch && gh pr merge <n> --squash`, or a background check-runs loop), never repeated model turns.
- Check [[Decisions log]] before changing behaviour; don't revisit dropped ideas.
- Hub code must stay Python 3.8 compatible and stdlib-light.

## Where to look
| Task | Start at |
|---|---|
| Add/fix a skill | [[Skills]] → the skill note → [[skills-registry]]; risky actions get an `ask` ([[brain-permissions]]) |
| Self-upgrade (council + Claude Code PRs) | [[skills-self_upgrade]], [[upgrade_core]], [[hub-hub_upgrade]] |
| Model choice, cost, prompts | [[Brain MOC]], [[LLM routing]], [[brain-llm]] |
| Wake word, mic, voice | [[Audio MOC]] |
| Room hub / Nano (and the helper Nano) | [[Room hub]], [[Hub code MOC]], [[Jetson Nano]], [[hub-helper_link]] |
| How the vault looks (space theme) | [[Hikari Cosmos]] |
| Phone | [[Phone app]], [[telegram_bot]], [[skills-phone]] |
| GUI / orb / settings window | [[gui]], [[settings_window]], [[brain-settings]] |
| Settings & keys | [[Config keys]], [[Env keys]], [[Free AI keys]] |
| Saved state | [[Memory files]] |
| Tests / CI / releases | [[Testing]], [[CI and updates]] |
| What's broken | [[Known issues]] |
| What to build next (his own ideas) | [[Suggestions]] (`yes` rows first) |
| What changed when | [[Change history]] |
| Who does what (Claude vs Gemini) | [[Claude and Gemini]], [[Handoff]] |

## Vault conventions
- Every note has frontmatter: `type` (index, moc, code, note, reference, decision, issue, plan, log), `tags`, `summary` (one line), `updated`. Code notes also have `path` and `area`.
- Code notes are named `<folder>-<module>` (e.g. `skills-weather`); root files use the module name (e.g. `main`). Alias = `<module>.py`.
- Code notes under `Code/` are generated from docstrings; the source file wins if they disagree.
- Folders: `00 Inbox`, `10 Architecture`, `20 Hardware`, `30 Plans`, `40 Decisions`, `50 Reference`, `Code/`, `90 Templates`.
- The vault is `Hikari/` in the repo root, committed (UI state, themes and other people's plugins are git-ignored; our own plugin [[Hikari Cosmos]] is committed).

## Keeping it current
After a change: update the touched code note's summary if it changed, add a row to [[Decisions log]] for any new decision, tick/add [[Known issues]], and bump `updated`, and rewrite [[Handoff]].
