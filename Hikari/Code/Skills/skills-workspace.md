---
type: code
area: skills
path: skills/workspace.py
summary: "Doc workspace: Hikari briefs an article or PDF, and you both edit the brief"
aliases: [workspace.py]
tags: [code, skills]
updated: 2026-12-02
---
# skills/workspace.py

Doc workspace: Hikari briefs an article or PDF, and you both edit the brief.

## Docstring (more)
"Brief this article" takes what's on screen (the web page in your browser, or
the PDF / Word file you have open), snaps that window to the left half of the
screen and opens Hikari's brief on the right half, in the same holographic
style as the whiteboard. You type in the brief directly; by voice you can ask
"make section 2 shorter" or "add a point about the costs" and it changes in
front of you. A file or link that isn't on screen opens in Hikari's own reader
on the left instead. Briefs autosave as Markdown in Documents/Jarvis Docs, and
"save it as a Word doc" makes a .docx beside it. Free models write it first.

## Public names
- `read_html`
- `is_jarvis_window`
- `his_window`
- `on_screen`
- `find_source`
- `write_brief`
- `revise`
- `to_word`
- `state`
- `url`
- `pane_open`
- `open_pane`
- `brief_document`
- `edit_brief`
- `read_brief`
- `save_brief_as_word`
- `view_document`
- `find_window`
- `split_screen`

## Uses
`brain`, `skills`

## Tests
`tests/test_workspace.py`

## Lines
784

Part of [[Skills]]

Dec 2: violet/gold Ultron look from [[theme]] (was cyan, then amber).
