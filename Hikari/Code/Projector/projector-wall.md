---
type: code
area: projector
path: projector/wall/
summary: "Projector wall scenes: Minecraft pictures/world + music, lofi, aurora, fireplace, rain, starfield, galaxy, clock, weather, calendar, lyrics, photos, focus timer"
aliases: [Projector wall scenes, projector_wall.py, mode.py]
tags: [code, projector, music]
updated: 2026-12-16
---
# Projector wall scenes

Wall mode for [[projector-core]]: `projector/wall/__init__.py` sets `MODE = WallMode`. Voice: [[skills-projector_wall]].

- `mode.py`: `WallMode` (scene list `SCENES`, `find(spoken name)`, fades 0.5 s between scenes, "change the scene" cycles `CYCLE`, `set_brightness` (min 10%), dims to 20% when the camera hasn't seen him for 2 min, remembers scene + brightness in `memory/wall.json`).
- `pen.py`: `Pen` wraps the core Canvas and scales every colour by brightness (pictures darkened once per step and cached).
- `context.py`: time, playing track (Windows media session via `winrt-Windows.Media.Control`, else what Hikari started), sound level (real loopback with `pip install soundcard`, else a soft beat while music plays), weather (Open-Meteo, 15 min), next events (2 days, 5 min), presence (camera, only if already running).
- `art.py`: `own_pictures()` = his picture(s) from `WALL_MINECRAFT_IMAGE` (file or folder; default `assets/wall/minecraft_cabin.jpg`, his upload), `load_file`. Generated Minecraft-style pictures from the free picture services ([[skills-images]]), cached in `memory/wall_art/`; drawn one by one on the first Minecraft start.
- `minecraft.py`: `MinecraftArt` ("minecraft", default: his own picture as-is, no weather, now-playing card + clock; "next picture" flips a folder; only with `WALL_MINECRAFT_IMAGE = ""`: a generated picture every 4 min with snow/fireflies) and `MinecraftWorld` ("minecraft world": 3 parallax block-hill layers, trees, square sun/moon, flat clouds, 20 min day/night, stars, live-weather snow/rain, fireflies at night). Commands: "make it snow/rain/clear/night/day", "next picture".
- `ambient.py`: Starfield (speed follows the music), Aurora, Galaxy, Fireplace, RainWindow, Lofi room.
- `info.py`: Clock, Weather, Calendar, Lyrics (lrclib.net, free; synced line when Windows gives the position), Pomodoro focus wall (25/5, "start the focus timer for 50", pause/resume), Slideshow (`WALL_PHOTOS` or ~/Pictures, 12 s, fades).
- `base.py`: `WallScene`, `Particles` (snow, rain, fireflies, embers), `now_playing_card` (bars move to the level), `corner_clock`.

Config: `WALL_MINECRAFT_IMAGE` (in config.py). Optional (getattr, not in config.py): `WALL_PHOTOS`, `WALL_MINECRAFT_MUSIC` (folder of his own Minecraft songs, played as an .m3u first), `WALL_MINECRAFT_QUERY` (Apple Music search, default "Minecraft Volume Alpha C418").

Tests: `tests/test_projector_wall.py` (every scene 30 frames under 400 draw calls, dark backgrounds, fades, dim/away, skill).

## Wall video (Dec 16)
- `video.py` `WallVideo`: wall mode loops `WALL_VIDEO_URL` (default youtube h8UpC5JbMU0) full screen. Downloaded once by yt-dlp into `memory/wall_video/` (H.264 <= `WALL_VIDEO_MAX_HEIGHT`, 720). Players: Jetson = GStreamer `nvv4l2decoder ! nvoverlaysink` (hardware, restarted each pass), else mpv `--loop-file=inf`, else ffplay. Sound off unless `WALL_VIDEO_SOUND` (audio as mpv `--audio-file`).
- While it plays the scenes don't update or draw. Any scene request ('change the scene', 'show the aurora') stops it; `wall_scene` action `video` / `play_video()` brings it back. No URL / player / download = the scenes (fallback).
