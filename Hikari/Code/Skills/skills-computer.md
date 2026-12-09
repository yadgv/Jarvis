---
type: code
area: skills
path: skills/computer.py
summary: "Use the computer: 'open YouTube and search for lo-fi music', 'turn on dark mode', 'find the email from Sam and open it'"
aliases: [computer.py]
tags: [code, skills]
updated: 2026-12-08
---
# skills/computer.py

Use the computer: "open YouTube and search for lo-fi music", "turn on dark mode", "find the email from Sam and open it".

## Docstring (more)
Step 2 of screen control. Hikari hands the task to a bigger model with
Claude's computer use toolset; it looks at screenshots and clicks/types on
your real desktop until the task is done.

Safety:
- Emergency stop: slam the mouse into any corner of the screen. The next
  action raises pyautogui's fail-safe and the task stops at once.
- Before anything that sends, buys, deletes, posts or submits, it stops and
  asks ("CONFIRM: ..."); Hikari asks you and only goes on if you say yes.
- Text on the screen (emails, web pages) is never treated as instructions.
- It won't type passwords or payment details, and stops after
  COMPUTER_MAX_STEPS rounds.

Needs: pip install pillow pyautogui (Windows).

## Public names
- `Stopped` (class)
- `Screen` (class)
- `use_computer`

## Uses
`brain`, `skills`

## Tests
`tests/test_computer.py`

## Lines
417

Part of [[Skills]]
- Dec 7 log: a file job refused here now says "no file was saved" and names make_file; the model had told him notes were saved when nothing was.
