---
type: code
area: skills
path: skills/background.py
summary: "Long jobs run in the background, so he can talk to Hikari meanwhile"
aliases: [background.py]
tags: [code, skills]
updated: 2026-12-01
---
# skills/background.py

Long jobs run in the background, so he can talk to Hikari meanwhile.

## Docstring (more)
Screen control, carrying out a file sort, 3D parts, documents, whiteboard
drawings and "what's the buzz" research can take a while. Asked for in a live
conversation, they start here and Hikari says he's on it; he can be asked
anything else in the meantime. When a job finishes, he tells you at the next
quiet moment (not in the middle of another conversation).

Screen-control jobs use the mouse and keyboard, so only one runs at a time:
the next one waits its turn. The others run side by side.

"What are you working on?" lists them; "cancel that" stops one.

## Public names
- `Task` (class)
- `enabled`
- `wants`
- `start`
- `active`
- `list_tasks`
- `cancel_task`

## Uses
`brain`, `skills`

## Lines
205

Part of [[Skills]]

`spoken_result(task)` turns a finished job's result into a plain line (file names, not paths; stops at notes for the model). If it can, `_announce` queues it with the `SAY` prefix and `main.tell_task_result` speaks it with no model call; failures and questions still go to the model.
