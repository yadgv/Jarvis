"""Desk mode hand tracking by voice: "calibrate the desk", "move the cursor left a bit", "reset the
nudge", "is hand tracking working?". The tracking itself is projector/desk; the projector core
(skills/projector.py) turns desk mode on/off. parse() answers these with no model (brain/offline.py).
"""
import re

_NUDGE = {"left": (-1, 0), "right": (1, 0), "up": (0, -1), "down": (0, 1)}
_STEP = {"tiny": 0.005, "small": 0.01, "big": 0.03}


def desk_control(a=None):
    a = a or {}
    action = a.get("action") or "status"
    try:
        import projector.desk as desk
    except Exception as e:
        return "Desk mode isn't installed ({}).".format(e)
    mode = desk.active()
    if mode is None:
        if action == "status":
            return "Desk mode is off. Say 'desk mode' to turn it on, sir."
        return "Desk mode isn't on, sir. Say 'desk mode' first."
    tr = mode._tracker()
    if action == "calibrate":
        mode.calibrate()
        return "Calibrating the desk. Keep your hands off it for a few seconds, sir."
    if action == "nudge":
        d = a.get("direction") or ""
        dx, dy = _NUDGE.get(d, (0, 0))
        step = _STEP.get(a.get("amount") or "small", 0.01)
        tr.cal.move(dx * step, dy * step)
        return "Moved it {}, sir.".format(d)
    if action == "reset_nudge":
        tr.cal.reset_nudge()
        return "Nudge reset, sir."
    st = tr.status()
    if not st["running"]:
        return "Desk mode is on but the hand tracker isn't running."
    return "Tracking with {} at {} fps, {} hand{} in view, {}.".format(
        st["finder"], st["fps"], st["hands"], "" if st["hands"] == 1 else "s",
        "calibrated" if st["calibrated"] else "not calibrated yet (say 'calibrate the desk')")


def _run(a=None):
    """desk_control here, or on the room hub when the projector is plugged in there (PROJECTOR_ON_HUB)."""
    import os
    if not os.environ.get("HIKARI_HUB_SIDE"):
        try:
            import config
            hub = bool(getattr(config, "PROJECTOR_ON_HUB", False))
        except Exception:
            hub = False
        if hub:
            import room_hub
            return room_hub.projector("desk_control", a or {}) or \
                "I couldn't reach the room hub, sir; the projector is plugged in there."
    return desk_control(a)


def parse(text):
    """(tool, args) for a desk-tracking sentence, else None."""
    t = re.sub(r"[^a-z ]", " ", (text or "").lower())
    t = re.sub(r"\s+", " ", t).strip()
    if re.search(r"\b(re)?calibrat\w* (the )?(desk|projector|camera|hands?|tracking)\b", t) or \
            re.search(r"\b(desk|projector|hand tracking) calibration\b", t):
        return "desk_control", {"action": "calibrate"}
    if re.search(r"\breset (the )?(nudge|cursor offset)\b", t):
        return "desk_control", {"action": "reset_nudge"}
    m = re.search(r"\b(?:move|shift|nudge) (?:the )?(?:cursor|pointer|dot|tracking) (left|right|up|down)"
                  r"(?: (a (?:tiny )?bit|a little|a lot|more))?", t)
    if m:
        amt = m.group(2) or ""
        amount = "big" if "lot" in amt else "tiny" if "tiny" in amt else "small"
        return "desk_control", {"action": "nudge", "direction": m.group(1), "amount": amount}
    if re.search(r"\b(is )?hand tracking (working|on|status)\b|\bcan you see my hands\b", t):
        return "desk_control", {"action": "status"}
    return None


SKILLS = [
    {"name": "desk_control", "description": (
        "Desk mode hand tracking (projector pointed at the desk, camera sees his hands): 'calibrate the desk' "
        "(calibrate), 'move the cursor left a bit' (nudge + direction + amount), reset the nudge, or "
        "'is hand tracking working?' (status)."),
     "parameters": {"type": "object", "properties": {
         "action": {"type": "string", "enum": ["calibrate", "nudge", "reset_nudge", "status"]},
         "direction": {"type": "string", "enum": ["left", "right", "up", "down"]},
         "amount": {"type": "string", "enum": ["tiny", "small", "big"]}}, "required": ["action"]},
     "run": lambda a=None: _run(a)},
]
