---
type: code
area: root
path: mind.py
summary: "Hikari's mind: linked markdown notes (ideas, tasks, facts, people, insights, problems, journal), recall, background tasks, idle thinker, PC<->hub sync"
aliases: [mind.py]
tags: [code, root, brain, memory]
updated: 2026-12-09
---
# mind.py

Long-term memory like a brain (ziad, Dec 9). Shared by PC ([[skills-mind_tools]]) and hub ([[hub-nano_hub]] `Hub.mind`). Python 3.8, stdlib only. Design: [[Hikari's mind]].

- **Store**: one Obsidian markdown note per idea / task / fact / person / insight / problem, one journal note per day and device. Folders `Ideas/ Tasks/ Facts/ People/ Insights/ Problems/ Journal/` + `Today.md` dashboard + `state.json` + `vectors.json`. PC `memory/mind/`, hub `~/.jarvis-hub/mind/`. Open the folder as its own Obsidian vault.
- **Recall**: rare-word scoring (plurals folded) + recency + one hop along links + optional embeddings -> `recall(text)` lines in the PC prompt (`brain/llm.py`) and hub `FreeBrain.think`.
- **Background tasks** (`add_task`, `tick` every minute): `think` (local model one step further every `every` h, `passes` times, then a summary + insight note), `watch` (GET a page, tell him on change), `remind`. Only the primary device runs them (hub if paired). Tasks hitting `HARD_NO` (copy of [[hub-agency]]'s, test keeps them equal) are never run.
- **Idle thinker** (`sleep_pass`, every 30 min; deep at `MIND_DEEP_HOUR` 3): rescan his Obsidian edits, journal -> facts/ideas/todos (kept until the model answers), merge duplicates (primary only), link related notes both ways, one stale idea a day (14 days quiet), problems from failed/overdue tasks + host checks (said once, closed when gone), nightly review insight (deep), Today.md. Model calls happen outside the lock.
- **Telling him**: `notify(key, text)`; a host answer of False (quiet hours, muted) is retried on later passes for 3 days.
- **Sync**: `sync(post)` / `serve_sync(payload)`; newer `stamp` wins, deletes are tombstones (purged after 30 days), 150 notes per round. Hub calls PC `/mind/sync` every 10 min while the PC is up.
- **Voice** (`answer`, hub): "I have an idea: ...", "think about X in the background", "watch https://...", "add a task: ...", "what are my tasks", "I'm done with ...", "what are you thinking about", "what ideas do I have about X", "is everything okay", "how's your memory".

Tests: `tests/test_mind.py`.
