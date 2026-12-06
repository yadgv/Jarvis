---
type: code
area: skills
path: skills/quick_actions.py
summary: "Tier 1 of PC control: do it directly, with no screenshots and no big model"
aliases: [quick_actions.py]
tags: [code, skills]
updated: 2026-12-06
---
# skills/quick_actions.py

Tier 1 of PC control: do it directly, with no screenshots and no big model.

## Docstring (more)
Settings pages open by their ms-settings: link, dark mode flips a registry
value, websites and searches open as links, folders open in Explorer. Each of
these is one cheap tool call instead of a screen-control task that sends
several screenshots to the bigger model. Only fixed, known actions are here;
nothing runs an arbitrary command.

The tiers (see also skills/ui_automation.py and skills/computer.py):
  1. these direct actions
  2. app_controls: read an app's buttons as text and click them by name
  3. use_computer: screenshots, only when 1 and 2 can't do it

## Public names
- `browser_key`
- `browser_path`
- `open_url`
- `log_tier`
- `open_settings`
- `dark_mode`
- `open_website` (`search`, `browser` and `play` may be null: Groq rejects calls that send null for a plain string)
- `youtube_playlist`
- `youtube_video`
- `open_folder`
- `set_brightness`

## Lines
294

Part of [[Skills]]
