"""Learning his habits, and following up on what he said he'd do (ziad, Dec 8).

RoutineLearner (~/.jarvis-hub/habits_seen.jsonl + routines.json):
  Every light / routine command he gives is noted with its time. When the same command happened on
  HUB_ROUTINE_DAYS (4) different days of the last 14 within 20 minutes of the same time of day, Hikari asks
  once, a little before that time: "You usually turn on focus mode around 4 PM. Want me to do it for you?"
  "yes" -> done automatically from then on (if he's home and hasn't done it yet that day), logged with why;
  "no" -> never asked again. "Stop doing focus mode automatically", "what do you do automatically".
FollowUps (~/.jarvis-hub/followups.json):
  "I need to / I have to / I should / I gotta <do something>" is noted. At HUB_FOLLOWUP_HOUR (18) the next day
  Hikari asks "Earlier you said you needed to <x>. Did you get to it?" "yes/done" closes it, "no/not yet"
  asks again the next day, at most 3 times. "What's on my list", "I finished <x>".

No model. Python 3.8, stdlib only."""
import json
import os
import re
import threading
import time
from datetime import datetime, timedelta

YES = re.compile(r"^(?:yes|yeah|yep|yup|sure|ok(?:ay)?|please|do it|go ahead|sounds good|definitely|i did|done)\b")
NO = re.compile(r"^(?:no|nope|nah|not yet|don'?t|no thanks|never)\b")
WINDOW = 20  # minutes either side
ASK_WITHIN = 15 * 60  # his yes/no counts this long after the question


def _read(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _write(path, data):
    try:
        with open(path, "w") as f:
            json.dump(data, f)
    except OSError:
        pass


def _clock(minute):
    h, m = divmod(int(minute), 60)
    return "{}{} {}".format(h % 12 or 12, ":{:02d}".format(m) if m else "", "AM" if h < 12 else "PM")


def command_key(text):
    """A command worth learning -> a short key (None for anything else)."""
    t = (text or "").lower().strip()
    if re.search(r"\b(?:turn|switch|put) (?:on|off) (?:the |my )?lights?\b|\blights? (?:on|off)\b", t):
        return "lights " + ("off" if re.search(r"\boff\b", t) else "on")
    return None


SAY = {"lights on": "turn the lights on", "lights off": "turn the lights off", "routine:focus": "start focus mode",
       "routine:mood": "set the mood", "routine:movie": "put on movie mode", "routine:party": "start party mode",
       "routine:morning": "do your good morning routine", "routine:sleep": "do your good night routine"}
RUN = {"lights on": "turn on the lights", "lights off": "turn off the lights", "routine:focus": "focus mode",
       "routine:mood": "set the mood", "routine:movie": "movie mode", "routine:party": "party mode",
       "routine:morning": "good morning", "routine:sleep": "good night"}
STOP_AUTO = re.compile(r"\b(?:stop|don'?t|quit) (?:doing |running |turning )?(.+?) (?:automatically|on your own|for me)\b|"
                       r"\bstop the automatic (.+)$")
LIST_AUTO = re.compile(r"\bwhat (?:do you do|have you (?:automated|learned)|routines? do you run) "
                       r"(?:automatically|on your own|for me)?|\bwhat have you learned about me\b")


class RoutineLearner:
    def __init__(self, folder, clock=time.time):
        self.seen_path = os.path.join(folder, "habits_seen.jsonl")
        self.path = os.path.join(folder, "routines.json")
        self.clock = clock
        self.state = _read(self.path, {})  # key -> {"status": "auto"|"no"|"asked", "minute": m, "asked": t}
        self.lock = threading.Lock()
        self.need = int(os.getenv("HUB_ROUTINE_DAYS", "4") or 4)
        self.pending = None  # (key, minute, asked at)

    def saw(self, key, now=None, auto=False):
        """He (or we, auto=True) did `key` now."""
        if not key:
            return
        line = {"t": self.clock() if now is None else now, "k": key}
        if auto:
            line["auto"] = 1
        with self.lock:
            try:
                with open(self.seen_path, "a") as f:
                    f.write(json.dumps(line) + "\n")
            except OSError:
                pass

    def _seen(self, now, days=14):
        out = []
        try:
            with open(self.seen_path) as f:
                for line in f:
                    try:
                        e = json.loads(line)
                    except ValueError:
                        continue
                    if now - e.get("t", 0) <= days * 86400:
                        out.append(e)
        except OSError:
            pass
        return out

    def done_today(self, key, now):
        day = datetime.fromtimestamp(now).date()
        return any(e["k"] == key and datetime.fromtimestamp(e["t"]).date() == day for e in self._seen(now, 1))

    def habits(self, now=None):
        """{key: minute of day} for each command he does at about the same time on enough days."""
        now = self.clock() if now is None else now
        by_key = {}
        for e in self._seen(now):
            if e.get("auto"):
                continue
            d = datetime.fromtimestamp(e["t"])
            by_key.setdefault(e["k"], []).append((d.date(), d.hour * 60 + d.minute))
        found = {}
        for key, hits in by_key.items():
            best = None
            for _, m in hits:
                days = {d for d, m2 in hits if abs(m2 - m) <= WINDOW}
                if len(days) >= self.need and (best is None or len(days) > best[0]):
                    near = sorted(m2 for _, m2 in hits if abs(m2 - m) <= WINDOW)
                    best = (len(days), near[len(near) // 2])
            if best:
                found[key] = best[1]
        return found

    def tick(self, now, nudger, run, home=lambda: True):
        """now: datetime. Asks about new habits, runs the automated ones. run(text) -> reply."""
        stamp = now.timestamp()
        minute = now.hour * 60 + now.minute
        for key, m in self.habits(stamp).items():
            st = self.state.get(key, {})
            if st.get("status") == "auto":
                continue
            if st.get("status") in ("no", "asked") or key not in SAY:
                continue
            if m - 25 <= minute <= m - 5 and home() and not self.done_today(key, stamp):
                text = "Sir, you usually {} around {}. Want me to do that for you automatically from now on?".format(
                    SAY[key], _clock(m))
                if nudger.send("routine-ask:" + key, text, "you did it on {}+ days at about {}".format(
                        self.need, _clock(m)), here_only=True):
                    self.state[key] = {"status": "asked", "minute": m, "asked": stamp}
                    self.pending = (key, m, stamp)
                    _write(self.path, self.state)
        for key, st in self.state.items():
            if st.get("status") != "auto":
                continue
            m = st["minute"]
            if m <= minute <= m + 3 and home() and not self.done_today(key, stamp):
                self.saw(key, stamp, auto=True)
                reply = run(RUN.get(key, key))
                nudger.why.add("did '{}' on my own".format(RUN.get(key, key)),
                               "you usually do it around {} and said I could".format(_clock(m)), stamp)
                if reply and key.startswith("routine:"):
                    nudger.send("routine-run:" + key, reply, "your usual " + RUN.get(key, key), here_only=True)

    def answer(self, text, now=None):
        now = self.clock() if now is None else now
        if self.pending and now - self.pending[2] < ASK_WITHIN:
            key, m, _ = self.pending
            if YES.search(text):
                self.pending = None
                self.state[key] = {"status": "auto", "minute": m}
                _write(self.path, self.state)
                return "Done. I'll {} around {} when you're home. Say stop doing it automatically to undo.".format(
                    SAY[key].replace("your", "the"), _clock(m))
            if NO.search(text):
                self.pending = None
                self.state[key] = {"status": "no", "minute": m}
                _write(self.path, self.state)
                return "Okay, I won't ask about that again."
        if LIST_AUTO.search(text):
            auto = ["{} at {}".format(RUN.get(k, k), _clock(s["minute"])) for k, s in self.state.items()
                    if s.get("status") == "auto"]
            return ("I do these for you: " + "; ".join(auto) + ".") if auto else \
                "Nothing yet. When I notice you do something at the same time most days, I'll offer to do it."
        m = STOP_AUTO.search(text)
        if m:
            what = (m.group(1) or m.group(2) or "").strip()
            words = [w for w in re.findall(r"[a-z]+", what) if len(w) > 2 and w not in ("the", "mode")]
            hit = [k for k, s in self.state.items() if s.get("status") == "auto"
                   and (any(w in (k + " " + RUN.get(k, "")) for w in words) or not words)]
            if hit:
                for k in hit:
                    self.state[k]["status"] = "no"
                _write(self.path, self.state)
                return "Okay, I'll stop doing {} on my own.".format(RUN.get(hit[0], hit[0]))
        return None


# ---------- follow-ups on what he said he'd do ----------

INTENT = re.compile(r"\bi (?:need|have|got|gotta|should|must|want|'ve got|have got) to (.{4,70}?)(?:[.!,]|$| but | and then )",
                    re.I)
SKIP = re.compile(r"^(?:know|ask|hear|see|find out|check|tell|say|go to (?:bed|sleep)|sleep|turn|set|play|stop|"
                  r"think|be honest|admit|leave now|go now|pee|use the)\b")
LIST_ASK = re.compile(r"\bwhat(?:'s| is) on my (?:list|to ?do(?: list)?)\b|\bmy to ?do list\b|"
                      r"\bwhat (?:did i say i|do i) (?:need|have) to do\b")
FINISHED = re.compile(r"\bi (?:finished|did|completed|done with|got done with|already did) (.{3,60})$")


class FollowUps:
    def __init__(self, folder, clock=time.time):
        self.path = os.path.join(folder, "followups.json")
        self.clock = clock
        self.items = _read(self.path, [])
        self.hour = int(os.getenv("HUB_FOLLOWUP_HOUR", "18") or 18)
        self.pending = None  # (item, asked at)

    def _save(self):
        _write(self.path, self.items[-50:])

    def heard(self, text, now=None):
        """Note "I need to X" from what he said (not questions)."""
        now = self.clock() if now is None else now
        t = (text or "").strip()
        if t.endswith("?") or re.match(r"(?i)^(?:do|should|what|how|when|where|why|can|could|would)\b", t):
            return None
        m = INTENT.search(t)
        if not m:
            return None
        task = m.group(1).strip().rstrip(".")
        if SKIP.match(task.lower()) or len(task.split()) < 2 or \
                re.search(r"\b(?:remind|timer|alarm|minutes?|hours?|o'?clock|tonight at|tomorrow at)\b", task, re.I):
            return None
        if any(i["task"].lower() == task.lower() and not i.get("done") for i in self.items):
            return None
        self.items.append({"task": task, "t": now, "asks": 0})
        self._save()
        return task

    def open(self):
        return [i for i in self.items if not i.get("done") and i.get("asks", 0) < 3]

    def tick(self, now, nudger):
        if now.hour != self.hour:
            return
        stamp = now.timestamp()
        today = now.date()
        for i in self.open():
            said = datetime.fromtimestamp(i["t"])
            if said.date() >= today or i.get("last_ask") == str(today):
                continue
            when = "yesterday" if said.date() == today - timedelta(days=1) else "on " + said.strftime("%A")
            if nudger.send("followup:{}:{}".format(i["task"][:30], today),
                           "Sir, {} you said you needed to {}. Did you get to it?".format(when, i["task"]),
                           "you said you needed to " + i["task"]):
                i["asks"] = i.get("asks", 0) + 1
                i["last_ask"] = str(today)
                self.pending = (i, stamp)
                self._save()
            return  # one a day

    def answer(self, text, now=None):
        now = self.clock() if now is None else now
        if self.pending and now - self.pending[1] < ASK_WITHIN:
            item = self.pending[0]
            if YES.search(text):
                item["done"] = True
                self.pending = None
                self._save()
                return "Nice, crossed it off."
            if NO.search(text):
                self.pending = None
                return "No worries. I'll check again tomorrow." if item["asks"] < 3 else \
                    "Okay, I'll stop asking about that one."
        if LIST_ASK.search(text):
            items = self.open()
            return ("You said you needed to: " + "; ".join(i["task"] for i in items[-6:]) + ".") if items else \
                "Your list is empty, sir."
        m = FINISHED.search(text)
        if m:
            words = [w for w in re.findall(r"[a-z]+", m.group(1).lower()) if len(w) > 3]
            hit = [i for i in self.open() if words and sum(w in i["task"].lower() for w in words) >= 1]
            if hit:
                hit[0]["done"] = True
                self._save()
                return "Nice, crossed off " + hit[0]["task"] + "."
        return None
