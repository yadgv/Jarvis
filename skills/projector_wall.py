"""Projector wall mode by voice: scenes, Minecraft music, dimming.

"play Minecraft music" -> the Minecraft playlist/album (Apple Music, his local
folder if WALL_MINECRAFT_MUSIC is set, YouTube as the last fallback) and the
Minecraft scene on the wall. "wall mode, Minecraft", "change the scene",
"next track", "dim the wall", "make it snow", "start the focus timer".
The scenes themselves live in projector/wall/; the window is the projector core's.
"""
import os
import re

import config

MC_QUERY = "Minecraft Volume Alpha C418"
MC_TRACK = ("Minecraft – Volume Alpha", "C418")
AUDIO = (".mp3", ".m4a", ".flac", ".wav", ".ogg", ".aac")


def on_hub():
    if os.environ.get("HIKARI_HUB_SIDE"):  # this is the hub (it can't import the whole skills package)
        return False
    from skills import projector
    return projector.on_hub()


def _on_hub(args):
    import room_hub
    return room_hub.projector("wall_scene", args) or \
        "I couldn't reach the room hub, sir; the projector is plugged in there."


def _wall(start=True):
    """The running WallMode, switching the projector to wall mode first. (mode, error message)."""
    try:
        from projector import modes
    except ImportError:
        return None, "The projector part of Hikari isn't installed yet."
    try:
        cur = modes.current()
        if start and getattr(cur, "name", "") != "wall":
            modes.switch("wall")
            cur = modes.current()
    except Exception as e:  # noqa: BLE001
        return None, f"I couldn't start the projector: {e}"
    if getattr(cur, "name", "") != "wall" or not hasattr(cur, "set_scene"):
        return None, "The projector isn't in wall mode."
    return cur, ""


_SCENE_NAMES = (r"minecraft(?: world)?|lo-?fi|aurora|northern lights|fire ?place|rain|starfield|stars|galaxy|clock|weather|"
                r"calendar|lyrics|photos|pomodoro")


def parse(t, showing=False):
    """(tool, args) for a wall-scene sentence, else None. showing: wall mode is on now, so "change the scene"
    or "make it night" mean the wall. Used by the room hub (hub/hub_projector.py), no model."""
    t = re.sub(r"[^\w\s%'-]", " ", (t or "").lower())
    t = re.sub(r"\s+", " ", re.sub(r"^\s*(?:please|can you|could you) |\bplease\s*$", " ", t)).strip()
    m = re.fullmatch(r"(?:put|show|play|set)(?: up)? (?:me )?(?:the |a |an |my )?(" + _SCENE_NAMES + r")(?: scene)?"
                     r" on the (?:wall|projector)|wall mode (?:with )?(?:the )?(" + _SCENE_NAMES + r")", t)
    if m:
        return "wall_scene", {"action": "show", "scene": m.group(1) or m.group(2)}
    m = re.fullmatch(r"(?:(dim)|(brighten)) the wall|(?:make )?the wall (dimmer|brighter)|"
                     r"(?:set |put )?(?:the )?wall (?:brightness )?(?:to |at )?(\d{1,3})(?: ?%| percent)?", t)
    if m:
        if m.group(4):
            return "wall_scene", {"action": "brightness", "value": max(10, min(100, int(m.group(4))))}
        return "wall_scene", {"action": "dim" if m.group(1) or m.group(3) == "dimmer" else "brighter"}
    if re.fullmatch(r"play the wall video|wall video", t):
        return "wall_scene", {"action": "video"}
    if not showing:
        return None
    if re.fullmatch(r"(?:change|switch) (?:the )?(?:scene|wall|wall scene)|next (?:wall )?scene", t):
        return "wall_scene", {"action": "next"}
    if re.fullmatch(r"(?:previous|last) (?:wall )?scene", t):
        return "wall_scene", {"action": "previous"}
    if re.fullmatch(r"what(?:'s| is) (?:on the wall|the scene|this scene)|(?:what|which) scene is (?:this|on|it)", t):
        return "wall_scene", {"action": "status"}
    m = re.fullmatch(r"(?:show|switch to|change to|put on) (?:me )?(?:the )?(" + _SCENE_NAMES + r")(?: scene)?", t)
    if m:
        return "wall_scene", {"action": "show", "scene": m.group(1)}
    if re.fullmatch(r"make it (?:snow|rain|night|day|sunset|sunrise|morning)|next picture", t):
        return "wall_scene", {"action": "command", "say": t}
    return None


def _local_minecraft():
    """Play his own Minecraft music folder (WALL_MINECRAFT_MUSIC) as a playlist in his default player."""
    folder = os.path.expanduser(getattr(config, "WALL_MINECRAFT_MUSIC", "") or "")
    if not folder or not os.path.isdir(folder):
        return None
    songs = sorted(os.path.join(r, n) for r, _d, ns in os.walk(folder) for n in ns if n.lower().endswith(AUDIO))
    if not songs:
        return None
    m3u = os.path.join(config.MEMORY_DIR, "minecraft.m3u")
    with open(m3u, "w", encoding="utf-8") as f:
        f.write("#EXTM3U\n" + "\n".join(songs) + "\n")
    try:
        os.startfile(m3u)   # noqa: S606  (Windows: opens in his default player)
    except (AttributeError, OSError) as e:
        print(f"[wall] can't open {m3u}: {e}")
        return None
    return f"Playing your Minecraft music ({len(songs)} songs)."


def minecraft_music(a=None):
    a = a or {}
    played = _local_minecraft()
    if not played:
        from skills import music
        query = getattr(config, "WALL_MINECRAFT_QUERY", "") or MC_QUERY
        played = music.play_music({"query": query, "kind": "album" if query == MC_QUERY else "playlist"})
    if on_hub():
        said = _on_hub({"action": "show", "scene": a.get("look") or "minecraft"})
        return f"{played} {said}"
    wall, why = _wall()
    if not wall:
        return f"{played} ({why})"
    wall.music_hint(*MC_TRACK)
    wall.set_scene(a.get("look") or "minecraft")
    return f"{played} Minecraft's on the wall."


def wall_scene(a):
    action = (a.get("action") or "show").lower()
    scene = (a.get("scene") or "").strip()
    if action in ("next_track", "previous_track", "pause_music"):
        from skills import pc_control
        return pc_control.media({"action": {"next_track": "next", "previous_track": "previous",
                                            "pause_music": "pause"}[action]})
    if on_hub():  # Dec 22: the projector is on the hub, but these still changed the PC's own (unseen) wall
        return _on_hub(a)
    wall, why = _wall(start=action != "status")
    if not wall:
        return why
    if action == "show":
        if not scene:
            return f"On the wall: {wall.scene_name()}."
        if "minecraft" in scene.lower() and "music" in scene.lower():
            return minecraft_music({})
        title = wall.set_scene(scene)
        if not title:
            from projector.wall.mode import names
            return f"I don't have a '{scene}' scene. I have: {', '.join(names())}."
        return f"{title} on the wall."
    if action in ("next", "change"):
        return f"{wall.next_scene()} on the wall."
    if action == "previous":
        return f"{wall.next_scene(-1)} on the wall."
    if action in ("dim", "brighter", "brightness"):
        v = a.get("value")
        if action == "brightness" and v is not None:
            pct = wall.set_brightness(value=float(v) / 100 if float(v) > 1 else float(v))
        else:
            pct = wall.set_brightness(delta=-0.25 if action == "dim" else 0.25)
        return f"Wall at {pct}%."
    if action == "command":
        said = a.get("say") or scene
        out = wall.scene_command(said)
        return out or f"The {wall.scene_name()} scene doesn't do '{said}'."
    if action == "video":
        return "Playing the wall video." if wall.play_video() else "There's no wall video set (WALL_VIDEO_URL)."
    if action == "status":
        return f"On the wall: {wall.scene_name()}."
    return "Say video, show, next, previous, dim, brighter, brightness, command or a music action."


SKILLS = [
    {
        "name": "minecraft_music",
        "description": (
            "Play Minecraft music AND put the Minecraft scene on the projector wall. Use for 'play Minecraft "
            "music', 'Minecraft vibes', 'wall mode, Minecraft'. look: 'minecraft' (his Minecraft picture, default) "
            "or 'minecraft world' (the moving pixel world with day and night)."
        ),
        "parameters": {"type": "object", "properties": {
            "look": {"type": "string", "enum": ["minecraft", "minecraft world"]}}},
        "run": minecraft_music,
    },
    {
        "name": "wall_scene",
        "description": (
            "Projector WALL scenes. action show + scene (minecraft, minecraft world, lofi, aurora, fireplace, rain, "
            "starfield, galaxy, clock, weather, calendar, lyrics, photos, pomodoro); next/previous ('change the "
            "scene'); dim / brighter / brightness (value 10-100) ('dim the wall'); next_track / previous_track / "
            "pause_music; command + say for the scene itself ('make it snow', 'make it night', 'next picture', "
            "'start the focus timer for 50', 'pause the timer'); video ('play the wall video': the YouTube loop wall mode starts with); status. NOT for 'wall mode'/'desk mode'/"
            "'projector off' alone (the projector tool does those)."
        ),
        "parameters": {"type": "object", "properties": {
            "action": {"type": "string", "enum": ["show", "next", "previous", "dim", "brighter", "brightness",
                                                  "next_track", "previous_track", "pause_music", "command",
                                                  "video", "status"]},
            "scene": {"type": "string"},
            "value": {"type": "number"},
            "say": {"type": "string", "description": "His words, for action command"}},
            "required": ["action"]},
        "run": wall_scene,
    },
]
