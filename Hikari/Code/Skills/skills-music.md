---
type: code
area: skills
path: skills/music.py
summary: "Play a song, artist, album or playlist by name in the Apple Music app"
aliases: [music.py]
tags: [code, skills]
updated: 2026-12-01
---
# skills/music.py

Play a song, artist, album or playlist by name in the Apple Music app.

## Docstring (more)
Apple Music for Windows has no API to start a track, so Hikari opens the app
and first drives it through its buttons' names (UI Automation, no screenshots).
If that can't find the song, it falls back to screen control (use_computer),
which needs Claude and takes several seconds. Pause/skip/volume use the media
keys instead (the 'media' skill), which is instant.

## Public names
- `playlists`
- `all_playlists`
- `youtube_playlists`
- `offer_intent`
- `offer_question`
- `offer_open`
- `pick_playlist`
- `answer_offer`
- `playlist_request`
- `play_playlist`
- `play_music`

## Uses
`skills`, `skills.quick_actions`

## Tests
`tests/test_music.py`

## Lines
223

Part of [[Skills]]
