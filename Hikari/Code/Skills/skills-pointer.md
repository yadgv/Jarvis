---
type: code
area: skills
path: skills/pointer.py
summary: "Hikari's own pointer, for showing him things on screen: 'where's the export button?', 'show me how to add a slide number in PowerPoint'"
aliases: [pointer.py]
tags: [code, skills]
updated: 2026-12-01
---
# skills/pointer.py

Hikari's own pointer, for showing him things on screen: "where's the export button?", "show me how to add a slide number in PowerPoint".

## Docstring (more)
A glowing arrow glides to the thing and rings it with a label
(pointer_overlay.py: a see-through, click-through window, so his own mouse is
never touched). Finding the thing is free and stays on the PC:
1. the browser extension, for web pages (where an element is on the page)
2. Windows UI Automation: every app's buttons, menus and boxes with their places
3. Windows' own OCR word boxes, for anything drawn as pixels
No screenshots go to Claude.

"Show me how to ..." plans the steps with a free model from the buttons he can
see, points at the first one, and "next" moves on (each step is found again
then, because the screen changes as he clicks).

## Public names
- `score`
- `core`
- `find_in_browser`
- `best_match`
- `find_with_uia`
- `ocr_match`
- `find_with_ocr`
- `covered`
- `own_rects`
- `focused_box`
- `locate`
- `send`
- `alive`
- `show`
- `tint`
- `point_at`
- `test_pointer`
- `hide_pointer`
- `show_me_how`
- `inside`
- `wait_for_step`
- `guide_next`
- `guide_back`
- `guide_active`

## Uses
`brain`, `skills`

## Tests
`tests/test_pointer.py`

## Lines
786

Part of [[Skills]]

`show_me_how` refuses hands-on tasks (wire, solder, circuit...): on Dec 1 it pointed at the 3D viewer for "wire an LED". "Get rid of the mouse/pointer" is routed straight to `hide_pointer` (`skills.hide_pointer_intent`).
