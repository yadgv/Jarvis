"""The Lock-in app's side on the hub: a small copy of today, and answers about it.

The app (phone_web/lockin/) lives on his phone and keeps the main copy. It sends today's small copy when it
opens or something changes: POST /lockin/sync (phone token). PC Hikari asks through POST /lockin/pc.
Only the newest copy is kept (~/.jarvis-hub/lockin.json). It never holds a missed prayer, notes or a place.

Nothing here goes to a model, the chat history, the stats or the log: see Hub.answer in nano_hub.py.
Phrases: lockin_words.py. Python 3.8, stdlib only."""
import json
import os
import re
import sys
import threading
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import lockin_words as words  # noqa: E402

DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
UNREACHABLE = "I can't reach the hub's other half, sir. Tap it in the app."


def clock(ms):
    return datetime.fromtimestamp(ms / 1000.0).strftime("%I:%M %p").lstrip("0")


def join(items):
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def _number(v, low, high):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not low <= v <= high:
        raise ValueError
    return int(v)


def _text(v, most=80):
    if not isinstance(v, str):
        raise ValueError
    return " ".join(v.split())[:most]


def _day(v):
    if not isinstance(v, str) or not DAY.fullmatch(v):
        raise ValueError
    return v


def checked(body):
    """Only the known parts of a copy, each the right kind. Raises when something is wrong."""
    at = _number(body["at"], 1, 1e14)
    if not isinstance(body["logged"], list) or not isinstance(body["goals"], list) or len(body["goals"]) > 20:
        raise ValueError
    times = {}
    for day, t in list(body["times"].items())[:20]:
        times[_day(day)] = {p: _number(t[p], 1, 1e14) for p in words.PRAYERS}
    day = _day(body["day"])
    if day not in times:
        raise ValueError
    return {"day": day, "at": at, "paused": bool(body.get("paused")),
            "logged": [p for p in words.PRAYERS if p in body["logged"]],
            "goals": [{"id": _text(g["id"]), "name": _text(g["name"]), "tiny": _text(g.get("tiny") or ""),
                       "done": bool(g.get("done"))} for g in body["goals"]],
            "sleep": _number(body.get("sleep") or 0, 0, 2880), "times": times}


class Names:
    """Camera Nano (split hub): only the goal names, so it knows which sentences to pass on without recording them.
    The AI Nano sends them when they change. None = the app isn't connected."""
    def __init__(self, folder):
        self.path, self.goals = os.path.join(folder, "lockin_names.json"), None
        try:
            with open(self.path, encoding="utf-8") as f:
                self.set(json.load(f), save=False)
        except (OSError, ValueError):
            pass

    def set(self, goals, save=True):
        if goals is None:
            self.goals = None
            _forget(self.path)
        elif isinstance(goals, list) and all(isinstance(g, dict) for g in goals):
            self.goals = [{k: str(g.get(k) or "")[:80] for k in ("id", "name", "tiny")} for g in goals[:20]]
            if save:
                _write(self.path, self.goals)

    def matches(self, text):
        return self.goals is not None and words.read(text, self.goals) is not None


def _write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd = os.open(path + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f)
    os.replace(path + ".tmp", path)


def _forget(path):
    try:
        os.remove(path)
    except FileNotFoundError:
        pass


class LockIn:
    def __init__(self, folder, log=print, now=time.time):
        self.path, self.log, self.now = os.path.join(folder, "lockin.json"), log, now
        self.lock = threading.RLock()
        self.copy = None
        try:
            with open(self.path, encoding="utf-8") as f:
                self.copy = checked(json.load(f)["copy"])
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            pass

    def _save(self):
        _write(self.path, {"copy": self.copy})

    # --- the app and the PC ---------------------------------------------------------------------------------
    def sync(self, body):
        if isinstance(body, dict) and body.get("forget") is True:  # "Disconnect" in the app
            with self.lock:
                self.copy = None
                _forget(self.path)
            return {"ok": True}
        try:
            copy = checked(body)
        except (KeyError, ValueError, TypeError, AttributeError):
            return {"error": "That isn't a copy from the Lock-in app."}
        with self.lock:
            self.copy = copy
            self._save()
        return {"ok": True, "waiting": []}

    def for_pc(self, body):
        """PC Hikari: {} = the goal names and prayer times, {"text": ..} = an answer (None = not for the app)."""
        if "text" in body:
            return {"reply": self.answer(str(body["text"])[:500])}
        return {"goals": self.goals(), "times": self.times()}

    def goals(self):
        return [{k: g[k] for k in ("id", "name", "tiny")} for g in (self.copy or {}).get("goals", [])]

    def times(self):
        return dict((self.copy or {}).get("times", {}))

    # --- his words ------------------------------------------------------------------------------------------
    def today(self):
        """Today in the app's sense (Fajr to Fajr), or None when the app's times don't reach this far."""
        now, times = self.now() * 1000, self.times()
        past = [d for d in times if times[d]["fajr"] <= now]
        day = max(past) if past else None
        if day and (day != max(times) or now < times[day]["fajr"] + 23 * 3600 * 1000):
            return day
        return None

    def matches(self, text):
        """Is this for the Lock-in app? Then nothing else may see it."""
        return bool(self.copy) and words.read(text, self.goals()) is not None

    def answer(self, text):
        """What to say, or None when it isn't about the Lock-in app (or the app isn't connected yet)."""
        with self.lock:
            said = words.read(text, self.goals()) if self.copy else None
            if said is None:
                return None
            if "ask" in said:
                return self._left()
            if "in_app" in said:
                return "Mark that one in the app, sir."
            return "I can't log by voice yet, sir. Tap it in the app."

    def _left(self):
        day, now = self.today(), self.now() * 1000
        if not day:
            return "I don't have your day yet, sir. Open the Lock-in app."
        times, copy = self.copy["times"], self.copy
        come = [p for p in words.PRAYERS if times[day][p] <= now]
        if copy["day"] != day:
            return "I haven't heard from the app today. By the times, {} {} come in. Open the app to update me.".format(
                join([p.title() for p in come]), "has" if len(come) == 1 else "have")
        if copy["paused"]:
            return "Today is paused, sir."
        left = [p.title() for p in come if p not in copy["logged"]] + [
            g["name"].replace(", ", " ") for g in copy["goals"] if not g["done"]]
        said = "As of {}, ".format(clock(copy["at"]))
        said += "you have {} left.".format(join(left)) if left else "nothing is left right now."
        after = [(at, p) for d in times for p, at in times[d].items() if at > now]
        if after:
            at, p = min(after)
            said += " Next is {} at {}.".format(p.title(), clock(at))
        return said
