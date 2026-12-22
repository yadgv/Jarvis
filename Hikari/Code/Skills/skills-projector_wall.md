---
type: code
area: skills
path: skills/projector_wall.py
summary: "Voice for the projector wall: 'play Minecraft music', scenes, change the scene, dim the wall, next track, scene commands"
aliases: [projector_wall.py]
tags: [code, skills, projector, music]
updated: 2026-12-16
---
# skills/projector_wall.py

- `minecraft_music`: his `WALL_MINECRAFT_MUSIC` folder (.m3u in his default player), else [[skills-music]] `play_music` (Apple Music album, YouTube fallback); then switches the projector to wall mode, Minecraft scene, and tells the now-playing card the song.
- `wall_scene`: action show/next/previous/dim/brighter/brightness/next_track/previous_track/pause_music/command/status. "Wall mode"/"desk mode"/"projector off" stay with [[skills-projector]].
- Reaches the mode through `projector.modes.switch('wall')` / `current()`. Scenes: [[projector-wall]].

Dec 22: `parse(t, showing)` for no-model sentences; with the projector on the hub every scene tool is sent there ([[hub-hub_projector]]).
