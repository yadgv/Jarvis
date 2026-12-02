---
type: code
area: root
path: theme.py
summary: "Hikari's look shared by every window: black, violet glow ramp with a gold accent, thin HUD lines, mono font"
aliases: [theme.py]
tags: [code, root, gui]
updated: 2026-12-02
---
# theme.py

Design tokens for the Ultron/JARVIS-style look (Dec 2 2026). Main colour is ziad's violet 148,0,211 (#9400d3); accent is gold #ffc94d (opposite violet on the colour wheel). The first version was amber; switched the same day. Used by [[gui]] (orb, panel), [[settings_window]] and the default orb colours in [[brain-settings]]. The phone app (`hub/phone_web/index.html`, `stats.html`, `orb.js`) copies the same hex values into CSS, so change both.

- Ramp: BG #06020a, PANEL, EDGE, FAINT #3d0a5c, DIM #5a0a8a, MID #9400d3, GLOW #b44dff (alias AMBER), GOLD #ffc94d accent, HOT #f5e6ff; TEXT #efe2ff, MUTED, OK, ERROR #ff3d6e.
- `ORB`: per-state orb colour (idle violet #9400d3, listening brighter violet #b44dff with gold sparks from gui.py SPARK, thinking magenta #ff3df0, speaking pale lavender #e0b0ff). Gold is used sparingly: sparks, the open mic button, Claude days on Stats.
- `MONO` (Consolas / DejaVu Sans Mono) for labels, `SANS` for body text.
- Palette idea from the MIT-licensed SAGAR-TAMANG/ultron-by-sagar-builds (ideas only, no code).
