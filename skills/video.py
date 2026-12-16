"""Control the video he's watching: loop it, pause/play, restart, skip, jump, speed.

    "Loop the video" / "stop looping" / "play it from the start"
    "Skip 30 seconds" / "go back 10 seconds" / "jump to 2:15" / "play it at 1.5x"

Browser videos (YouTube, Canvas lectures, anything with a <video>) go through
the Hikari eyes extension (browser_bridge.video), which acts on the tab in
front or, failing that, a tab playing sound. Without the extension, VLC and
Windows Media Player in front get their own keys (VLC: L loops, Media Player:
Ctrl+T repeats); anything else gets an honest "I can't" instead of a promise.
"""
import re
import sys

ACTIONS = ("loop_on", "loop_off", "loop_toggle", "play", "pause", "restart", "seek", "skip", "speed", "status")


def _clock(v):
    """Seconds from 90, '90', '1:30', '1:02:03', '2 minutes 15 seconds'."""
    if v is None or v == "":
        return None
    if isinstance(v, (int, float)):
        return float(v)
    t = str(v).strip().lower()
    if re.fullmatch(r"-?\d+(?:\.\d+)?", t):
        return float(t)
    if re.fullmatch(r"\d+(?::\d{1,2}){1,2}", t):
        total = 0
        for part in t.split(":"):
            total = total * 60 + int(part)
        return float(total)
    total, hit = 0.0, False
    for n, unit in re.findall(r"(\d+(?:\.\d+)?)\s*(h|hours?|m|min|mins|minutes?|s|sec|secs|seconds?)\b", t):
        hit = True
        total += float(n) * (3600 if unit.startswith("h") else 60 if unit.startswith("m") else 1)
    return total if hit else None


def _mmss(sec):
    sec = int(round(sec or 0))
    h, rest = divmod(sec, 3600)
    m, s = divmod(rest, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def _press_keys(*vks):
    import ctypes
    u = ctypes.windll.user32
    for vk in vks:
        u.keybd_event(vk, 0, 0, 0)
    for vk in reversed(vks):
        u.keybd_event(vk, 0, 2, 0)


def _desktop_player(action):
    """Loop in VLC / Media Player when one is in front (no extension needed). Reply or None."""
    if sys.platform != "win32" or not action.startswith("loop"):
        return None
    try:
        from skills import modes
        front = modes._front()
    except Exception:  # noqa: BLE001
        front = None
    exe = (front or ("", ""))[1] or ""
    if exe == "vlc.exe":
        _press_keys(0x4C)                 # L: VLC cycles loop all / loop one / off
        return ("I pressed VLC's loop key (L). VLC cycles loop all, loop one and off, so say it again to change "
                "it; tell him what it does in one short line.")
    if exe in ("microsoft.media.player.exe", "wmplayer.exe"):
        _press_keys(0x11, 0x54)           # Ctrl+T: repeat on/off
        return "Repeat toggled in Media Player (Ctrl+T)."
    return None


def video_control(a):
    action = str(a.get("action") or "status").lower().replace(" ", "_")
    if action == "loop":
        action = "loop_on"
    if action not in ACTIONS:
        return "Say loop on/off, play, pause, restart, seek, skip or speed."
    value = None
    if action in ("seek", "skip"):
        value = _clock(a.get("seconds") if a.get("seconds") not in (None, "") else a.get("value"))
        if value is None:
            return "How far? Say seconds or a time like 2:15."
        if action == "skip" and str(a.get("direction") or "").lower() in ("back", "backward", "backwards", "rewind"):
            value = -abs(value)
    if action == "speed":
        try:
            value = float(str(a.get("value") or a.get("speed") or "1").lower().rstrip("x"))
        except ValueError:
            return "What speed? For example 1.5."
    from skills import browser_bridge
    res = browser_bridge.video(action, value)
    if res and res.get("ok"):
        where = (res.get("title") or "the video").replace(" - YouTube", "")[:60]
        at = f" It's at {_mmss(res.get('time'))} of {_mmss(res.get('duration'))}." if res.get("duration") else ""
        if action.startswith("loop"):
            return (f"Looping is {'on' if res.get('loop') else 'off'} for {where}." +
                    (" It'll start over by itself at the end." if res.get("loop") else ""))
        if action == "speed":
            return f"Playing {where} at {res.get('rate')}x."
        if action == "status":
            return (f"{where}: {'playing' if res.get('playing') else 'paused'}, loop "
                    f"{'on' if res.get('loop') else 'off'}, {res.get('rate')}x.{at}")
        return f"Done: {action.replace('_', ' ')} on {where}.{at}"
    if res and res.get("error") == "no video":
        desktop = _desktop_player(action)
        return desktop or "I can't find a video playing in the browser. Is it open in a tab?"
    desktop = _desktop_player(action)
    if desktop:
        return desktop
    if action in ("play", "pause"):
        from skills import pc_control
        return pc_control.media({"action": action})
    return ("I can't control that video: the Hikari eyes browser extension isn't connected (or needs reloading, "
            "it got video controls in version 1.3). Tell him that in one sentence; don't claim it's done.")


SKILLS = [
    {
        "name": "video_control",
        "description": ("Control the video he's watching in the browser (YouTube, lectures) or VLC: loop it / "
                        "repeat it ('loop the video', 'put it on repeat', 'stop looping'), play, pause, restart "
                        "from the start, skip forward/back N seconds, jump to a time ('go to 2:15'), playback "
                        "speed ('1.5x'), or status. Use this instead of saying you did it."),
        "parameters": {"type": "object", "properties": {
            "action": {"type": "string", "enum": list(ACTIONS)},
            "seconds": {"type": "string", "description": "seek: the time to jump to ('2:15' or 135); "
                                                         "skip: how far ('30')"},
            "direction": {"type": "string", "enum": ["forward", "back"], "description": "skip only"},
            "value": {"type": "string", "description": "speed only, e.g. '1.5'"}},
            "required": ["action"]},
        "run": video_control,
    },
]
