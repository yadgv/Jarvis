---
type: code
area: root
path: theme.py
summary: "Hikari's look shared by every window: black, amber/gold glow ramp, thin HUD lines, mono font"
aliases: [theme.py]
tags: [code, root, gui]
updated: 2026-12-02
---
# theme.py

Design tokens for the Ultron/JARVIS-style look (Dec 2 2026). Used by [[gui]] (orb, panel), [[settings_window]] and the default orb colours in [[brain-settings]]. The phone app (`hub/phone_web/index.html`, `stats.html`, `orb.js`) copies the same hex values into CSS, so change both.

- Ramp: BG #050302, PANEL, EDGE, FAINT #553300, DIM #884400, MID #dd7700, AMBER #ffaa30, GOLD #ffcc66, HOT #fff0cc; TEXT #ffe6bf, MUTED, OK, ERROR.
- `ORB`: per-state orb colour (idle dim amber, listening pale gold, thinking ember orange, speaking bright amber).
- `MONO` (Consolas / DejaVu Sans Mono) for labels, `SANS` for body text.
- Palette idea from the MIT-licensed SAGAR-TAMANG/ultron-by-sagar-builds (ideas only, no code).
