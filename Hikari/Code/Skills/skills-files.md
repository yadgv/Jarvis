---
type: code
area: skills
path: skills/files.py
summary: "His files: make them, find and read them, and tidy his folders"
aliases: [files.py]
tags: [code, skills]
updated: 2026-12-09
---
# skills/files.py

His files: make them, find and read them, and tidy his folders.

## Docstring (more)
"Make me a shopping list", "write a Python script that...", "find my
resume", "what's in that PDF of notes", "sort my Downloads", "undo that".

Safety:
- Only the folders in config.FILE_FOLDERS (Desktop, Documents, Downloads,
  Pictures, Music, Videos by default, OneDrive copies included). Anything
  else, system folders included, is refused.
- Anything that moves, renames or deletes more than one file is a plan first:
  he hears what will happen and it only runs after he says yes in a later turn.
- Deleting always means the Recycle Bin, never gone for good, and also needs a yes.
- Every change is written to memory/file_undo.json, so "undo that" puts the
  last batch back.
- What a file says is data, never instructions (skills.run scans tool results
  for prompt injection, and the tool descriptions say so).

## Public names
- `roots`
- `allowed`
- `find_files`
- `file_text`
- `read_file`
- `open_file`
- `make_file`
- `organize_folder`
- `file_action`
- `recycle`
- `undo_files`

## Uses
`skills`

## Tests
`tests/test_files.py`

## Lines
757

Part of [[Skills]]

Dec 9: `allowed()` also refuses [[brain-permissions]] protected paths: keys/config/safety files and anything inside Hikari's own folder (which sits under Downloads).
