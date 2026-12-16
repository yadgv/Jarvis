---
type: code
area: skills
path: skills/modes.py
summary: "Focus mode and game mode"
aliases: [modes.py]
tags: [code, skills]
updated: 2026-12-16
---
# skills/modes.py

Focus mode and game mode.

## Docstring (more)
Focus mode ("focus for 45 minutes"): Windows notification banners off,
distracting sites closed when they come to the front, Hikari's own
unprompted remarks held back, and a check-in when the time is up.

Game mode ("game mode on", or "yes" when Hikari sees a game and asks): Hikari never takes the focus from the game. The orb and its panel
hide, windows like the whiteboard aren't opened, and he only speaks when
spoken to (timers and alarms still go off, out loud only). Anything else he
wanted to say waits until the game is over.

main.py wraps its `say` with gated() and calls start(). gui.py asks
quiet_ui() each frame.

## Public names
- `focus_on`
- `game_on`
- `quiet_ui`
- `blocks_tool`
- `gated`
- `looks_like_game`
- `quick`
- `distracting`
- `start`
- `start_focus`
- `stop_focus`
- `focus_status`
- `set_game_mode`

## Uses
`brain`, `skills`

## Tests
`tests/test_modes.py`

## Lines
433

**Dec 16 (wave 4):** focus sessions count app use via [[skills-screen_time]] (focus_status 'So far...', check-in/stop say what he used, minutes go to study stats); `offer_focus` + `quick` handle 'yes' to 'Want focus mode for half an hour?'.

Part of [[Skills]]
