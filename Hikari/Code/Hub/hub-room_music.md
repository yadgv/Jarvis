---
type: code
area: hub
path: hub/room_music.py
summary: "Music on the room hub: YouTube audio through the speaker (Apple Music has no Linux player)"
aliases: [room_music.py]
tags: [code, hub]
updated: 2026-12-17
---
# hub/room_music.py

Music on the room hub: YouTube audio through the speaker (Apple Music has no Linux player).

## Docstring (more)
yt-dlp finds the song, mpv plays it (audio only) through PulseAudio, so it comes out of
the same speaker as Hikari. Voice commands (handle() returns a reply, or None if the words
weren't about music):
  play <song / artist>      pause / resume      volume up / down      what's playing
  play my <name> playlist   a whole YouTube playlist, song after song ("shuffle ..." mixes it)
  skip / next song          previous song / go back
  stop / shut off music     stops the music and closes Chromium
His own playlists can be named in ~/.jarvis-hub/playlists.json: {"gym": "https://youtube.com/playlist?list=..."};
any other name is searched for as a YouTube playlist.
Runs on Python 3.8 (the Nano).

## Public names
- `playing`
- `now_playing`
- `ytdlp`
- `find`
- `play`
- `saved_playlists`
- `find_playlist`
- `play_playlist`
- `skip`
- `stop`
- `stop_music`
- `set_volume`
- `duck`
- `handle`

## Lines
367

Part of [[Room hub]]

Split hub (Dec 17): the AI Nano forwards these calls to the camera Nano, so music plays from the projector's HDMI speaker ([[hub-nano_hub]]).
