---
type: code
area: skills
path: skills/clipboard_tools.py
summary: "Smart clipboard: use what he just copied, plus clipboard history (memory only, no passwords)"
aliases: [clipboard_tools.py]
tags: [code, skills]
updated: 2026-12-15
---
# skills/clipboard_tools.py

Smart clipboard: do something with whatever he just copied.

## Docstring (more)
"Explain what I copied"        "Translate this to French"
    "Summarize what I copied"      "Fix the grammar in what I copied"
    "What does this error mean?"   "Copy that to my clipboard"

Works on text (pip install pyperclip; falls back to Tk or PowerShell). The
free models do the explaining; the copied text is treated as data, never as
instructions.

## Public names
- `read_clipboard`
- `copy_to_clipboard`
- `clipboard_history` (list / copy back / clear; RAM only, last 25, `looks_secret` skips passwords/keys; watcher `start()` uses GetClipboardSequenceNumber; off: CLIPBOARD_HISTORY)

## Lines
101

Part of [[Skills]]
