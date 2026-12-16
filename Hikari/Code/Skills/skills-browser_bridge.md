---
type: code
area: skills
path: skills/browser_bridge.py
summary: "The browser tells Hikari what's on the page: no screenshots, no clicking"
aliases: [browser_bridge.py]
tags: [code, skills]
updated: 2026-12-16
---
# skills/browser_bridge.py

The browser tells Hikari what's on the page: no screenshots, no clicking.

## Docstring (more)
A small extension for Chrome or Edge (the browser_extension folder, loaded
once with "Load unpacked") sends the tab you're looking at to Hikari over
localhost: its address, title, the page's readable text and what you've
selected. On request it also sends the page's code (the HTML you'd see with
Inspect element). Nothing leaves your PC.

Only the extension can post here: requests must come from a browser extension
(Origin chrome-extension://...), so a web page can't feed Hikari fake text.

## Public names
- `port`
- `connected`
- `current`
- `page_code`
- `find`
- `to_screen`
- `not_connected_hint`
- `start`

## Lines
219

**Dec 16:** `video(action, value)`: the extension (v1.3) runs the command on the playing/biggest <video> in the front tab or a tab playing sound (all frames). Used by [[skills-video]].

Part of [[Skills]]
