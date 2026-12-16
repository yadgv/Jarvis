"""Every desk app by kind, the words that name it, and a voice-phrase parser.

    parse_request("put a 10 minute timer on the desk")  -> ("timer", {"seconds": 600})
    parse_request("add a sticky note saying buy milk")   -> ("sticky", {"text": "buy milk"})
"""
import re

from projector.apps.drawing import DrawPad
from projector.apps.info import Calendar, Clock, Weather
from projector.apps.measure import Grid, Ruler
from projector.apps.media import ImageFrame, NowPlaying, WebCard
from projector.apps.model3d import MODELS, Model3D
from projector.apps.notes import Label, StickyNote, TodoList
from projector.apps.timers import Pomodoro, Stopwatch, Timer
from projector.apps.tools import Calculator, Coin, Dice

KINDS = {cls.kind: cls for cls in (StickyNote, TodoList, Label, Timer, Stopwatch, Pomodoro, Clock, Weather, Calendar,
                                   NowPlaying, ImageFrame, WebCard, DrawPad, Model3D, Ruler, Grid, Calculator, Dice,
                                   Coin)}

# Longest phrases first when matching.
ALIASES = {
    "sticky note": "sticky", "sticky": "sticky", "post-it": "sticky", "post it": "sticky", "note": "sticky",
    "to-do list": "todo", "to do list": "todo", "todo list": "todo", "to-do": "todo", "todo": "todo",
    "checklist": "todo", "list": "todo",
    "label": "label", "title": "label", "heading": "label", "banner": "label",
    "pomodoro": "pomodoro", "focus timer": "pomodoro", "study timer": "pomodoro",
    "stopwatch": "stopwatch", "stop watch": "stopwatch",
    "countdown": "timer", "timer": "timer",
    "clock": "clock", "time": "clock",
    "weather": "weather", "forecast": "weather",
    "calendar": "calendar", "schedule": "calendar", "agenda": "calendar", "events": "calendar",
    "now playing": "music", "music": "music", "song": "music", "player": "music", "spotify": "music",
    "photo": "photo", "picture": "photo", "image": "photo", "frame": "photo",
    "web page": "web", "webpage": "web", "website": "web", "link": "web",
    "sketch pad": "draw", "drawing pad": "draw", "draw pad": "draw", "sketch": "draw", "drawing": "draw",
    "whiteboard": "draw", "shape pad": "draw", "shapes": "draw",
    "hologram": "model", "3d model": "model", "3-d model": "model", "model": "model", "wireframe": "model",
    "ruler": "ruler", "measuring tape": "ruler", "tape measure": "ruler", "measure": "ruler",
    "cutting mat": "grid", "grid": "grid", "mat": "grid",
    "calculator": "calculator",
    "dice": "dice", "die": "dice",
    "coin": "coin",
}
for _k in KINDS:
    ALIASES.setdefault(_k, _k)
for _m in MODELS:
    ALIASES.setdefault(_m, "model")
ALIASES.update({"reactor": "model", "dna": "model", "earth": "model"})

_NUM = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "ten": 10, "fifteen": 15,
        "twenty": 20, "thirty": 30, "forty": 40, "forty-five": 45, "fifty": 50, "sixty": 60, "half an": 0.5}


def _num(tok):
    try:
        return float(tok)
    except ValueError:
        return float(_NUM.get(tok.lower(), 0))


def duration(text):
    """Seconds named in text ('5 minutes', 'an hour and a half', '90 sec'), or 0."""
    t = text.lower()
    total = 0.0
    for n, unit in re.findall(r"(\d+(?:\.\d+)?|half an|an|a|one|two|three|four|five|six|ten|fifteen|twenty|thirty|"
                              r"forty-five|forty|fifty|sixty)\s*-?\s*(hours?|hrs?|h\b|minutes?|mins?|m\b|seconds?|secs?|s\b)", t):
        mult = 3600 if unit.startswith("h") else (60 if unit.startswith("m") else 1)
        total += _num(n) * mult
    if "and a half" in t and total:
        total += 1800 if "hour" in t else 30
    return int(total)


def find_kind(text):
    t = " " + re.sub(r"[^a-z0-9\- ]", " ", text.lower()) + " "
    for phrase in sorted(ALIASES, key=len, reverse=True):
        if " %s " % phrase in t or " %ss " % phrase in t:
            return ALIASES[phrase]
    return None


def _said_text(text):
    m = re.search(r"(?:saying|that says|which says|says|with the words|reading|called|named|:)\s+(.+)$", text, re.I)
    if m:
        return m.group(1).strip().strip("\"'").rstrip(".")
    return ""


def parse_request(text):
    """(kind, opts) for a 'put X on the desk' phrase, or None."""
    kind = find_kind(text)
    if not kind:
        return None
    low = text.lower()
    opts = {}
    if kind in ("sticky", "label", "todo", "web"):
        said = _said_text(text)
        if said:
            opts["text"] = said
    if kind == "timer":
        opts["seconds"] = duration(text) or 300
        m = re.search(r"(?:for (?:the |my )?|called |named )([a-z ]+?) (?:timer|countdown)", low)
        if m and not re.search(r"\d|minute|hour|second", m.group(1)):
            opts["name"] = m.group(1).strip()
        else:
            m = re.search(r"\b([a-z]+) timer", low)
            if m and m.group(1) not in ("a", "the", "minute", "hour", "second", "my", "new", "second", "desk"):
                opts["name"] = m.group(1)
    if kind == "pomodoro":
        mins = duration(text) // 60
        if mins:
            opts["focus_min"] = mins
    if kind == "model":
        for name in sorted(MODELS, key=len, reverse=True):
            if name in low:
                opts["model"] = name
                break
        else:
            opts["model"] = {"reactor": "arc reactor", "dna": "helix", "earth": "globe"}.get(
                next((w for w in ("reactor", "dna", "earth") if w in low), ""), "arc reactor")
    if kind == "dice":
        m = re.search(r"(\d+|two|three|four|five|six)\s+dice", low)
        opts["count"] = int(_num(m.group(1))) if m else (1 if re.search(r"\b(a|one) die\b", low) else 2)
    if kind == "draw" and ("shape" in low or "snap" in low):
        opts["snap"] = True
    if kind == "web":
        m = re.search(r"(https?://\S+|\b[\w-]+\.(?:com|ca|org|net|io|edu)\S*)", text)
        if m:
            url = m.group(1)
            opts["url"] = url if url.startswith("http") else "https://" + url
    if kind == "photo":
        m = re.search(r"([A-Za-z]:\\[^\"']+\.(?:png|jpe?g|gif|bmp)|https?://\S+|/\S+\.(?:png|jpe?g|gif|bmp))", text, re.I)
        if m:
            opts["src"] = m.group(1)
    return kind, opts


def create(kind, **opts):
    cls = KINDS.get(kind) or KINDS.get(ALIASES.get(str(kind).lower(), ""))
    if cls is None:
        raise KeyError(kind)
    return cls(**opts)
