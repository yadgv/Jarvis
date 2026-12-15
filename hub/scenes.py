"""Scenes he makes himself, by voice or in the phone app (ziad, Dec 15 wave 2).

  "make a scene called gaming with purple lights at 40% and play synthwave"
  "gaming scene" / "scene gaming" / "gaming mode" / "start gaming"   -> runs it
  "what scenes do I have"                                            -> lists them
  "delete the gaming scene"                                          -> removes it

A scene = light (off, a colour or a white, brightness) + music (play something, or stop it).
Saved in ~/.jarvis-hub/scenes.json. The built-in routines (sleep, morning, mood, focus, party, movie,
leaving, home) stay in nano_hub.MACROS; BUILTIN maps them to a phrase so the app can run them too.
No model. Python 3.8, stdlib only."""
import json
import os
import re
import threading

BUILTIN = (  # name, phrase Hub.macro knows, what it does (for the app)
    ("morning", "good morning", "lights bright, morning brief"),
    ("focus", "focus mode", "cool white 100%, lofi"),
    ("movie", "movie mode", "blue 5%, music off"),
    ("mood", "set the mood", "red 15%, slow jams"),
    ("party", "party mode", "purple 100%, party mix"),
    ("leaving", "i'm leaving", "lights and music off, weather"),
    ("home", "i'm home", "warm light, welcome back"),
    ("sleep", "good night", "lights off, sleep sounds"),
)
_BUILTIN_NAMES = {b[0] for b in BUILTIN}
COLOURS = ("red", "green", "blue", "yellow", "orange", "purple", "violet", "pink", "cyan", "teal", "magenta",
           "warm white", "cool white", "daylight", "natural", "white", "warm", "cool")
MAX_SCENES = 30

_MAKE = re.compile(r"\b(?:make|create|save|add|set up|new)\b(?: me)? (?:a |the )?(?:new )?scene "
                   r"(?:called|named|for) ([a-z0-9][a-z0-9 '-]{0,24}?)(?:\s*(?::|,|\bwith\b|\bwhere\b|\bthat\b|$))(.*)$")
_DELETE = re.compile(r"\b(?:delete|remove|forget|drop)\b (?:the |my )?(?:scene )?([a-z0-9][a-z0-9 '-]{0,24}?)"
                     r"(?: scene)?$")
_LIST = re.compile(r"\b(?:what|which|list|show)\b.*\bscenes?\b")


def clean(text, keep=""):
    t = re.sub(r"[^a-z0-9%' " + keep + "-]", " ", (text or "").lower().replace("’", "'"))
    t = re.sub(r"^(?:hey |ok )?(?:hikari|nour)\b[ ,]*", "", " ".join(t.split()))
    return re.sub(r"\b(?:please|sir|now)\b", "", t).strip(" ,")


def parse_spec(words):
    """'purple lights at 40% and play synthwave' -> {"colour": "purple", "brightness": 40, "music": "synthwave"}."""
    w = clean(words)
    spec = {}
    if re.search(r"\blights? off\b|\b(?:turn|switch) (?:off )?the lights? off\b|\bno lights?\b|\bdark\b", w):
        spec["off"] = True
    else:
        for c in sorted(COLOURS, key=len, reverse=True):
            if re.search(r"\b" + c + r"\b", w):
                spec["colour"] = c
                break
        m = re.search(r"(\d{1,3})\s*(?:%|percent)", w)
        if m:
            spec["brightness"] = max(1, min(100, int(m.group(1))))
        elif re.search(r"\bdim\b", w):
            spec["brightness"] = 15
        elif re.search(r"\bbright\b", w):
            spec["brightness"] = 100
    m = re.search(r"\bplay(?:ing)? (.+?)(?: and\b.*)?$", w)
    if m and m.group(1).strip() not in ("nothing", "no music"):
        spec["music"] = m.group(1).strip()[:80]
    elif re.search(r"\b(?:no music|music off|stop (?:the )?music|silence|quiet)\b", w):
        spec["stop_music"] = True
    return spec


def describe(spec):
    bits = []
    if spec.get("off"):
        bits.append("lights off")
    elif spec.get("colour") or spec.get("brightness"):
        bits.append(" ".join(x for x in (spec.get("colour") or "", "{}%".format(spec["brightness"])
                                         if spec.get("brightness") else "") if x))
    if spec.get("music"):
        bits.append("play " + spec["music"])
    elif spec.get("stop_music"):
        bits.append("music off")
    return ", ".join(bits) or "nothing yet"


class Scenes:
    def __init__(self, folder, light=None, play=None, stop=None, builtin_run=None, log=print):
        """light(steps) with steps like [("colour", "purple"), ("brightness", 40)]; play(query); stop();
        builtin_run(phrase) runs a built-in routine (Hub.macro). All optional (tests)."""
        self.path = os.path.join(folder, "scenes.json")
        self.light, self.play, self.stop, self.builtin_run, self.log = light, play, stop, builtin_run, log
        self.lock = threading.Lock()
        try:
            with open(self.path) as f:
                data = json.load(f)
            self.saved = {str(k): v for k, v in data.items() if isinstance(v, dict)} if isinstance(data, dict) else {}
        except (OSError, ValueError):
            self.saved = {}

    def _save(self):
        try:
            with open(self.path, "w") as f:
                json.dump(self.saved, f, indent=1)
        except OSError as e:
            self.log("scenes: couldn't save: {}".format(e))

    # --- the store -------------------------------------------------------------------------------------------
    def put(self, name, spec):
        name = clean(name)[:25].strip()
        if not name or name in _BUILTIN_NAMES:
            return None
        spec = {k: spec[k] for k in ("off", "colour", "brightness", "music", "stop_music") if spec.get(k)}
        if spec.get("colour") and spec["colour"] not in COLOURS:
            spec.pop("colour")
        if spec.get("brightness"):
            spec["brightness"] = max(1, min(100, int(spec["brightness"])))
        if not spec:
            return None
        with self.lock:
            if name not in self.saved and len(self.saved) >= MAX_SCENES:
                return None
            self.saved[name] = spec
            self._save()
        return name

    def remove(self, name):
        with self.lock:
            if self.saved.pop(clean(name), None) is None:
                return False
            self._save()
        return True

    def listing(self):
        """For the app: built-ins first, then his own."""
        out = [{"name": n, "builtin": True, "does": d} for n, _p, d in BUILTIN]
        out += [{"name": n, "builtin": False, "does": describe(s), "spec": s} for n, s in sorted(self.saved.items())]
        return out

    # --- running ---------------------------------------------------------------------------------------------
    def run(self, name):
        """Run a scene by name. The reply, or None if there's no such scene."""
        name = clean(name)
        for n, phrase, _d in BUILTIN:
            if name == n:
                return self.builtin_run(phrase) if self.builtin_run else None
        spec = self.saved.get(name)
        if spec is None:
            return None
        steps = [("off", None)] if spec.get("off") else []
        if not steps:
            if spec.get("colour"):
                steps.append(("colour", spec["colour"]))
            if spec.get("brightness"):
                steps.append(("brightness", spec["brightness"]))
            if not steps:
                steps.append(("on", None))
        if self.light and (spec.get("off") or spec.get("colour") or spec.get("brightness")):
            self.light(steps)
        if spec.get("music") and self.play:
            self.play(spec["music"])
        elif spec.get("stop_music") and self.stop:
            self.stop()
        self.log("scene: {} ({})".format(name, describe(spec)))
        return "{} scene, sir.".format(name.capitalize())

    def which(self, text):
        """The name of one of his own scenes said in text ("gaming scene", "start gaming", "gaming mode"), or None."""
        t = clean(text)
        for name in sorted(self.saved, key=len, reverse=True):
            n = re.escape(name)
            if re.search(r"^(?:(?:start|run|do|turn on|switch to|put on|go|set)(?: the| my)? )?(?:" + n +
                         r"(?: scene| mode| time)?|scene " + n + r")$", t):
                return name
        return None

    def answer(self, text):
        """His words about scenes -> the reply, or None if it isn't about scenes."""
        t = clean(text)
        m = _MAKE.search(clean(text, keep=":,"))
        if m:
            name, spec = m.group(1).strip(), parse_spec(m.group(2))
            if clean(name) in _BUILTIN_NAMES:
                return "{} is already a built-in routine, sir. Pick another name.".format(name.capitalize())
            if not spec:
                return ("What should the {} scene do, sir? Say something like: make a scene called {} with "
                        "purple lights at 40% and play synthwave.".format(name, name))
            saved = self.put(name, spec)
            if not saved:
                return "I couldn't save that scene, sir (too many scenes?)."
            return "Saved the {} scene: {}. Say '{} scene' to run it.".format(saved, describe(spec), saved)
        if re.search(r"\bscene\b", t):
            m = _DELETE.search(t)
            if m:
                name = m.group(1).replace(" scene", "").strip()
                return ("Deleted the {} scene, sir.".format(name) if self.remove(name)
                        else "I don't have a {} scene, sir.".format(name))
        if _LIST.search(t):
            mine = sorted(self.saved)
            built = ", ".join(b[0] for b in BUILTIN)
            if not mine:
                return "Built in: {}. You haven't made any of your own yet, sir.".format(built)
            return "Yours: {}. Built in: {}.".format(", ".join(mine), built)
        name = self.which(t)
        return self.run(name) if name else None

    def phone(self, data):
        """POST /scenes from the app: {"run": name} | {"save": {"name":.., ...spec}} | {"delete": name}."""
        if data.get("run"):
            reply = self.run(str(data["run"]))
            return {"reply": reply or "No scene called {}.".format(data["run"])}
        if isinstance(data.get("save"), dict):
            s = data["save"]
            name = self.put(str(s.get("name") or ""), s)
            if not name:
                return {"error": "Give it a new name (not a built-in) and at least one setting."}
            return {"reply": "Saved {}.".format(name), "scenes": self.listing()}
        if data.get("delete"):
            ok = self.remove(str(data["delete"]))
            return {"reply": "Deleted." if ok else "Not found.", "scenes": self.listing()}
        return {"error": "run, save or delete"}
