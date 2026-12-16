"""The projector: wall mode, desk mode, off, brightness, test pattern.

    "Wall mode" / "projector on the wall"       "Desk mode" / "projector on the desk"
    "Projector off" / "turn off the projector"  "Projector on" (the last mode)
    "What mode are you in?" (while it's on)     "Projector test" / "show the test pattern"
    "Dim the projector" / "projector to 40%"    "Brighter" / "full brightness projector"
    "Which screen is the projector?"            (Ctrl+Alt+P turns it on/off)
With PROJECTOR_ON_HUB (default; the projector is on the room hub) the PC sends these to the hub.

The window and modes live in projector/ (see the vault note "Projector
design"). brain/offline.py calls parse() first, so these need no model.
"""
import os
import re

from projector import display, modes


def on_hub() -> bool:
    """The projector is plugged into the room hub (config.PROJECTOR_ON_HUB) and this is PC Hikari."""
    if os.environ.get("HIKARI_HUB_SIDE"):
        return False
    try:
        import config
        return bool(getattr(config, "PROJECTOR_ON_HUB", False))
    except Exception:
        return False


def via_hub(tool, fn):
    """fn(args), or the same tool run on the room hub when the projector is plugged in there."""
    def run(args=None):
        if on_hub():
            import room_hub
            return room_hub.projector(tool, args or {}) or \
                "I couldn't reach the room hub, sir; the projector is plugged in there."
        return fn(args or {})
    return run

_MODE = {"wall": "wall", "desk": "desk", "table": "desk"}
_P = r"(?:the )?projector"


def projector_mode(args):
    mode = str(args.get("mode", "")).lower().strip()
    if mode in ("off", "stop"):
        return modes.stop()
    if mode in ("status", "which", "what"):
        return modes.status()
    if mode in ("on", "", "last"):
        return modes.start()
    if mode == "toggle":
        return modes.toggle()
    return modes.start(_MODE.get(mode, mode))


def projector_brightness(args):
    disp = display.get()
    now = int(round(disp.brightness * 100))
    if "percent" in args and args["percent"] not in (None, ""):
        pct = int(float(args["percent"]))
    else:
        step = str(args.get("change", "")).lower()
        pct = {"dim": max(10, now - 30), "dimmer": max(10, now - 20), "brighter": min(100, now + 20),
               "full": 100, "max": 100}.get(step, now)
    return modes.set_brightness(pct)


def projector_test(args):
    return modes.test_pattern(bool(args.get("on", True)))


def projector_screens(args):
    found = display.monitors()
    rect = display.pick_monitor(0, found)
    pick = "No projector found yet; plug it in and set it to Extend (Win+P)." if rect is None else \
        f"I'd use the {rect[2]}x{rect[3]} one."
    return f"{display.describe_monitors(found)} {pick}"


def parse(t):
    t = (t or "").strip().lower().rstrip(".!?")
    if re.fullmatch(r"(?:switch to |go to |put (?:it|the projector) (?:in|on) |projector (?:on|in) (?:the )?)?"
                    r"(wall|desk|table)(?: mode)?(?: please)?", t) and ("mode" in t or "projector" in t):
        return "projector_mode", {"mode": _MODE[re.search(r"wall|desk|table", t).group(0)]}
    if re.fullmatch(rf"(?:put |show )?(?:it |yourself |hikari )?on the (wall|desk)(?: with {_P})?", t) \
            and "projector" in t:
        return "projector_mode", {"mode": re.search(r"wall|desk", t).group(0)}
    if re.fullmatch(rf"(?:turn |switch |shut )?(?:off|down) {_P}|{_P} off|(?:turn |switch |shut ){_P} (?:off|down)", t):
        return "projector_mode", {"mode": "off"}
    if re.fullmatch(rf"(?:turn |switch )?on {_P}|{_P} on|(?:turn |switch ){_P} on|start {_P}", t):
        return "projector_mode", {"mode": "on"}
    if re.fullmatch(r"(?:what|which) (?:projector )?mode (?:are you|is the projector|is it) (?:in|on)|"
                    rf"(?:what|which) mode is {_P} (?:in|on)|{_P} status", t):
        if "projector" in t or display.get().running:
            return "projector_mode", {"mode": "status"}
        return None
    if re.fullmatch(rf"(?:show |start |run )?(?:the |a )?(?:projector )?test pattern(?: on)?|{_P} test|test {_P}", t):
        return "projector_test", {"on": True}
    if re.fullmatch(r"(?:hide |stop |remove )(?:the )?(?:projector )?test pattern|test pattern off", t):
        return "projector_test", {"on": False}
    m = re.fullmatch(rf"(?:set |put )?{_P}(?: brightness)? (?:to |at )?(\d{{1,3}})(?: ?%| percent)?", t)
    if m:
        return "projector_brightness", {"percent": int(m.group(1))}
    m = re.fullmatch(rf"(dim|dimmer|brighter|brighten)(?: the)? {_P}|{_P} (dimmer|brighter)|"
                     rf"(full|max) brightness(?: on)? {_P}|make {_P} (dimmer|brighter)", t)
    if m:
        word = next(g for g in m.groups() if g)
        return "projector_brightness", {"change": "brighter" if word == "brighten" else word}
    if re.fullmatch(rf"(?:which|what) (?:screen|monitor|display) is {_P}|(?:find|list) (?:the )?(?:screens|monitors)"
                    rf"(?: for {_P})?", t):
        return "projector_screens", {}
    return None


SKILLS = [
    {
        "name": "projector_mode",
        "description": ("The projector: 'wall' mode (projector on the wall: ambient scenes, music art), 'desk' mode "
                        "(pointed down at the desk; the camera tracks his hands to move projected things), "
                        "'off', 'on' (last mode), 'status'."),
        "parameters": {"type": "object", "properties": {
            "mode": {"type": "string", "enum": ["wall", "desk", "off", "on", "status", "toggle"]}},
            "required": ["mode"]},
        "run": via_hub("projector_mode", projector_mode),
    },
    {
        "name": "projector_brightness",
        "description": "Projector brightness: percent 5-100, or change 'dim', 'dimmer', 'brighter', 'full'.",
        "parameters": {"type": "object", "properties": {
            "percent": {"type": "integer"},
            "change": {"type": "string", "enum": ["dim", "dimmer", "brighter", "full"]}}},
        "run": via_hub("projector_brightness", projector_brightness),
    },
    {
        "name": "projector_test",
        "description": "Show (on=true) or hide the projector test pattern: corners, grid, colours, resolution, for focus and aiming.",
        "parameters": {"type": "object", "properties": {"on": {"type": "boolean"}}},
        "run": via_hub("projector_test", projector_test),
    },
    {
        "name": "projector_screens",
        "description": "Which screens the PC sees and which one the projector window would use.",
        "parameters": {"type": "object", "properties": {}},
        "run": via_hub("projector_screens", projector_screens),
    },
]
