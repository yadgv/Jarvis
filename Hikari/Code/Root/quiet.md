---
type: code
area: root
path: quiet.py
summary: "quiet(tag, e) replaces except: pass; prints the ignored error only with HIKARI_DEBUG=1"
aliases: [quiet.py]
tags: [code, root]
updated: 2026-12-03
---
# quiet.py

A6 in [[Issues and fix plan]]. `quiet(tag, error)`: still ignores the error, but with `HIKARI_DEBUG=1` prints `[tag] ignored Error: msg`. Converted Dec 3: [[hub-nano_hub]], [[hub-hub_tasks]], [[telegram_bot]], [[brain-usage]]. Convert other files when you touch them (biggest left: gui.py, skills/pointer.py, skills/ui_automation.py, settings_window.py). Python 3.8, stdlib.
