"""Desk apps by voice (projector desk mode): put things on the desk, take them
off, and save/load whole desk layouts.

    "Put a 10 minute timer on the desk"       "Add a sticky note saying buy milk to the desk"
    "Put the arc reactor hologram on my desk" "Add a ruler / calculator / dice / clock to the desk"
    "Take the timer off the desk"             "Clear the desk"
    "What's on my desk?"                      "Save this desk as study" / "Load my study desk"

The apps themselves live in projector/apps/ (hands move, resize and use them).
"""
import re

from projector.apps import registry
from projector.apps.desk import get_desk

_ON = r"\b(?:on|to|onto|in) (?:the |my )?desk\b"
_OFF = r"\b(?:off|from) (?:the |my )?desk\b"


def _kinds_help():
    return ", ".join(sorted({k for k in registry.KINDS}))


def desk_add(a):
    request = (a.get("request") or "").strip()
    kind = (a.get("kind") or "").strip().lower()
    opts = {}
    if request:
        parsed = registry.parse_request(request)
        if parsed:
            kind, opts = kind or parsed[0], parsed[1] if (not kind or kind == parsed[0]) else {}
    kind = registry.ALIASES.get(kind, kind)
    if kind not in registry.KINDS:
        return "I can put these on the desk: %s." % _kinds_help()
    for key in ("text", "model", "url", "src", "name"):
        if a.get(key):
            opts[key] = a[key]
    if a.get("minutes"):
        opts["seconds" if kind == "timer" else "focus_min"] = float(a["minutes"]) * (60 if kind == "timer" else 1)
    if a.get("seconds") and kind == "timer":
        opts["seconds"] = float(a["seconds"])
    if a.get("count") and kind == "dice":
        opts["count"] = int(a["count"])
    if kind == "todo" and a.get("items"):
        opts["items"] = list(a["items"])
    if kind == "todo" and opts.get("text"):
        # 'add milk to my desk list' when a list is already out: add to it
        lists = get_desk().find("todo")
        if lists:
            for part in [p.strip() for p in opts["text"].replace(" and ", ",").split(",") if p.strip()]:
                lists[-1].add(part)
            get_desk().autosave()
            return "Added to the list on your desk."
    obj = get_desk().add(kind, **opts)
    print("[desk apps] added %s (%s)" % (obj.kind, obj.id))
    return "Done, %s is on the desk." % obj.label()


def desk_remove(a):
    what = (a.get("what") or "").strip()
    everything = bool(a.get("all"))
    if what.lower() in ("all", "everything", "") and everything or what.lower() in ("all", "everything"):
        get_desk().clear()
        return "Desk cleared."
    gone = get_desk().remove_matching(what, everything=everything)
    if not gone:
        return "There's no %s on the desk." % (what or "app")
    return "Took %s off the desk." % (gone[0].label() if len(gone) == 1 else "%d things" % len(gone))


def desk_list(a=None):
    return get_desk().describe()


def desk_layout(a):
    action = (a.get("action") or "").lower()
    name = (a.get("name") or "").strip()
    desk = get_desk()
    if action == "save":
        saved = desk.save_layout(name)
        return "Saved this desk as %s." % saved
    if action in ("load", "restore"):
        got = desk.load_layout(name)
        if got is None:
            have = desk.layouts()
            return "I don't have a %s desk. Saved: %s." % (name, ", ".join(have) if have else "none yet")
        return "Loaded your %s desk." % got
    if action == "delete":
        return "Deleted the %s desk." % name if desk.delete_layout(name) else "No %s desk to delete." % name
    have = desk.layouts()
    return "Saved desks: %s." % ", ".join(have) if have else "No saved desks yet. Say 'save this desk as study'."


# ---------- plain commands (brain/offline.py), no model needed ----------
def parse(t):
    t = t.lower().strip().rstrip(".!?")
    m = re.fullmatch(r"(?:save|store|remember) (?:this|my|the) desk(?: layout| setup)?(?: as| called| named)? (.+?)"
                     r"(?: desk| layout)?", t)
    if m:
        return "desk_layout", {"action": "save", "name": m.group(1)}
    m = re.fullmatch(r"(?:load|restore|bring back|open|set up|put back) (?:my |the )?(.+?) desk(?: layout| setup)?", t) or \
        re.fullmatch(r"(?:load|restore) (?:the |my )?desk(?: layout)? (?:called |named )?(.+)", t)
    if m and m.group(1) not in ("the", "my"):
        return "desk_layout", {"action": "load", "name": m.group(1)}
    if re.fullmatch(r"(?:list|show|what are) (?:my |the )?(?:saved )?desks?(?: layouts)?", t):
        return "desk_layout", {"action": "list"}
    if re.fullmatch(r"(?:what'?s|what is) on (?:the |my )?desk", t):
        return "desk_list", {}
    if re.fullmatch(r"(?:clear|empty|clean) (?:off )?(?:the |my )?desk(?: off)?", t):
        return "desk_remove", {"what": "all", "all": True}
    if re.search(_OFF, t) and re.match(r"(?:remove|take|get rid of|delete|close|clear|hide)\b", t):
        what = re.sub(_OFF, "", t)
        what = re.sub(r"^(?:remove|take|get rid of|delete|close|clear|hide)\s+(?:the |my |a |all )?", "", what).strip()
        what = re.sub(r"\s+off$", "", what)
        return "desk_remove", {"what": what, "all": t.startswith(("clear", "remove all", "take all"))}
    if re.search(_ON, t) and re.match(r"(?:put|add|place|show|throw|drop|give me|stick|project|pop|bring up|open)\b", t):
        if registry.parse_request(re.sub(_ON, "", t)):
            return "desk_add", {"request": re.sub(_ON, " ", t).strip()}
    return None


_KIND_ENUM = sorted(registry.KINDS)

SKILLS = [
    {
        "name": "desk_add",
        "description": ("Projector desk mode: put an interactive app on his desk that he moves with his hands. kind: "
                        "sticky (note), todo, label (big title), timer, stopwatch, pomodoro, clock, weather, calendar, "
                        "music (now playing + controls), photo, web (link card), draw (sketch pad; snap = shapes), "
                        "model (glowing 3D hologram: arc reactor, gear, sphere, globe, cube, torus, icosahedron, "
                        "pyramid, cylinder, helix, engine, chip, or an STL path), ruler, grid (cutting mat), "
                        "calculator, dice, coin. Or pass his words as request."),
        "parameters": {"type": "object", "properties": {
            "kind": {"type": "string", "enum": _KIND_ENUM},
            "request": {"type": "string", "description": "His words, e.g. 'a 10 minute pasta timer'"},
            "text": {"type": "string", "description": "Note/label/list text"},
            "minutes": {"type": "number"},
            "model": {"type": "string"},
            "url": {"type": "string"},
            "src": {"type": "string", "description": "Picture file path or URL"},
            "count": {"type": "integer", "description": "How many dice"}}},
        "run": desk_add,
    },
    {
        "name": "desk_remove",
        "description": "Take an app off the projected desk ('the timer', 'the note about milk'), or all of them.",
        "parameters": {"type": "object", "properties": {
            "what": {"type": "string"}, "all": {"type": "boolean"}}, "required": ["what"]},
        "run": desk_remove,
    },
    {
        "name": "desk_list",
        "description": "What's on the projected desk right now.",
        "parameters": {"type": "object", "properties": {}},
        "run": desk_list,
    },
    {
        "name": "desk_layout",
        "description": ("Projected desk layouts: save the apps on the desk under a name ('save this desk as study'), "
                        "load one, list or delete. Not PC window layouts (that's window_layout)."),
        "parameters": {"type": "object", "properties": {
            "action": {"type": "string", "enum": ["save", "load", "list", "delete"]},
            "name": {"type": "string"}}, "required": ["action"]},
        "run": desk_layout,
    },
]
