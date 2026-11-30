"""Habits and goals, tracked by voice. Works with no AI and no internet.

- Habits: "track a habit: workout", "I did my workout", "skipped reading today".
  Each day is logged, so Jarvis knows your streak and your week.
- Goals: "new goal: read 12 books", "add 1 to read 12 books", "how are my goals".
- Evening check-in (HABIT_CHECKIN_TIME): asks about any habit not ticked off today.
- Weekly recap (HABIT_RECAP_DAY at the check-in time): how the week went.

Saved in memory/habits.json:
  {"habits": {name: {"added": date, "days": {date: true/false}}},
   "goals": {name: {"target": n, "done": n, "unit": str, "added": date}},
   "asked": {"checkin": date, "recap": date}}
"""
import re
import threading
import time
from datetime import date, datetime, timedelta

import config
from brain import memory
from skills import timers

FILE = "habits.json"
CHECK_EVERY = 60  # seconds
_lock = threading.Lock()
_started = False


def _load():
    data = memory._read(FILE, {})
    data.setdefault("habits", {})
    data.setdefault("goals", {})
    data.setdefault("asked", {})
    return data


def _save(data):
    memory._write(FILE, data)


def _today():
    return date.today()


def _name(text):
    t = re.sub(r"[?!.,]+$", "", (text or "").lower().strip())
    t = re.sub(r"^(?:my|the|a|an|to)\s+", "", t)
    t = re.sub(r"\s+(?:habit|goal)$", "", t)
    return t.strip()


def _find(names, words):
    """The habit/goal whose name best matches the words (exact, then contained either way)."""
    w = _name(words)
    if not w:
        return None
    if w in names:
        return w
    hits = [n for n in names if w in n or n in w]
    if not hits:
        ws = set(w.split())
        hits = [n for n in names if ws & set(n.split())]
    return min(hits, key=len) if hits else None


def streak(days: dict, today: date = None) -> int:
    """Days in a row done, ending today (or yesterday, if today isn't logged yet)."""
    today = today or _today()
    d = today if days.get(today.isoformat()) else today - timedelta(days=1)
    n = 0
    while days.get(d.isoformat()):
        n += 1
        d -= timedelta(days=1)
    return n


def best_streak(days: dict) -> int:
    best = run = 0
    prev = None
    for k in sorted(k for k, v in days.items() if v):
        d = date.fromisoformat(k)
        run = run + 1 if prev and d - prev == timedelta(days=1) else 1
        best = max(best, run)
        prev = d
    return best


# ---------- tools ----------
def add_habit(a):
    name = _name(a.get("name"))
    if not name:
        return "What habit should I track?"
    with _lock:
        data = _load()
        if name in data["habits"]:
            return f"I'm already tracking {name}."
        data["habits"][name] = {"added": _today().isoformat(), "days": {}}
        _save(data)
    return f"Tracking {name}, sir. Tell me when you've done it each day."


def remove_habit(a):
    with _lock:
        data = _load()
        name = _find(data["habits"], a.get("name")) or _find(data["goals"], a.get("name"))
        if not name:
            return "I'm not tracking that."
        data["habits"].pop(name, None)
        data["goals"].pop(name, None)
        _save(data)
    return f"Stopped tracking {name}."


def check_in(a):
    """Mark a habit done (or not) for today or a given day. Unknown habits are added."""
    done = a.get("done", True)
    when = _today()
    if a.get("day") == "yesterday":
        when -= timedelta(days=1)
    elif a.get("day"):
        try:
            when = date.fromisoformat(a["day"])
        except ValueError:
            pass
    with _lock:
        data = _load()
        name = _find(data["habits"], a.get("name"))
        if not name:
            name = _name(a.get("name"))
            if not name:
                return "Which habit?"
            data["habits"][name] = {"added": when.isoformat(), "days": {}}
        data["habits"][name]["days"][when.isoformat()] = bool(done)
        _save(data)
        days = data["habits"][name]["days"]
    if not done:
        return f"Noted, no {name} {'today' if when == _today() else 'that day'}."
    s = streak(days)
    if s >= 2:
        return f"Nice work, sir. {name.capitalize()}: {s} days in a row."
    return f"Logged {name}, sir."


def habit_status(a=None):
    data = _load()
    if not data["habits"] and not data["goals"]:
        return "You're not tracking any habits or goals yet."
    today = _today().isoformat()
    lines = []
    for name, h in sorted(data["habits"].items()):
        mark = {True: "done", False: "skipped"}.get(h["days"].get(today), "not yet")
        lines.append(f"- {name}: {mark} today, streak {streak(h['days'])}")
    for name, g in sorted(data["goals"].items()):
        lines.append(f"- goal {name}: {_goal_progress(g)}")
    return "\n".join(lines)


def weekly_recap(a=None, today: date = None):
    today = today or _today()
    data = _load()
    if not data["habits"] and not data["goals"]:
        return "You're not tracking any habits or goals yet."
    week = [today - timedelta(days=i) for i in range(7)]
    parts = []
    for name, h in sorted(data["habits"].items()):
        start = date.fromisoformat(h.get("added", today.isoformat()))
        counted = [d for d in week if d >= start] or [today]
        done = sum(1 for d in counted if h["days"].get(d.isoformat()))
        parts.append(f"{name} {done} of {len(counted)} days (streak {streak(h['days'], today)}, "
                     f"best {best_streak(h['days'])})")
    for name, g in sorted(data["goals"].items()):
        parts.append(f"goal {name}: {_goal_progress(g)}")
    return "This week: " + "; ".join(parts) + "."


def _goal_progress(g):
    unit = f" {g['unit']}" if g.get("unit") else ""
    if g.get("target"):
        pct = round(100 * g["done"] / g["target"])
        return f"{_n(g['done'])} of {_n(g['target'])}{unit} ({pct}%)"
    return f"{_n(g['done'])}{unit} so far"


def _n(x):
    return int(x) if float(x).is_integer() else round(x, 2)


def add_goal(a):
    name = _name(a.get("name"))
    if not name:
        return "What's the goal?"
    target = a.get("target")
    if target is None:
        m = re.search(r"\b(\d+(?:\.\d+)?)\s*([a-z]+)?", name)
        if m:
            target = float(m.group(1))
            a.setdefault("unit", m.group(2) or "")
    with _lock:
        data = _load()
        data["goals"][name] = {"target": float(target) if target else None, "done": 0.0,
                               "unit": a.get("unit") or "", "added": _today().isoformat()}
        _save(data)
    return f"New goal: {name}. I'll keep count."


def goal_progress(a):
    with _lock:
        data = _load()
        name = _find(data["goals"], a.get("name"))
        if not name:
            return "I don't have that goal. Say 'new goal' first."
        g = data["goals"][name]
        if a.get("set") is not None:
            g["done"] = float(a["set"])
        else:
            g["done"] += float(a.get("amount", 1))
        _save(data)
    if g.get("target") and g["done"] >= g["target"]:
        return f"Goal reached, sir: {name}! Well done."
    return f"{name.capitalize()}: {_goal_progress(g)}."


# ---------- fixed phrases (no model needed) ----------
_DONE = re.compile(
    r"^(?:i |just )*(?:did|done|finished|completed|ticked off|check(?:ed)? off|mark(?:ed)?)\s+(?:my |the )?(.+?)"
    r"(?:\s+(?:as )?(?:done|complete|finished))?(?:\s+(today|yesterday))?$")
_SKIP = re.compile(r"^(?:i )?(?:skipped|missed|didn't do|did not do|no)\s+(?:my |the )?(.+?)"
                   r"(?:\s+(today|yesterday))?$")


def parse(t: str):
    """(tool name, args) for a simple habit/goal phrase, else None. `t` is
    already lower-cased and stripped of 'please', punctuation, etc."""
    m = re.match(r"(?:start |begin )?track(?:ing)?(?: a)? (?:new )?habit(?: called|:)? (.+)$|"
                 r"(?:add|new) (?:a )?habit(?: called|:)? (.+)$|track (?:my )?(.+?) (?:every ?day|daily)$", t)
    if m:
        return "add_habit", {"name": next(g for g in m.groups() if g)}
    m = re.match(r"(?:add |new |set )(?:a )?goal(?: called| to|:)? (.+)$", t)
    if m:
        return "add_goal", {"name": m.group(1)}
    m = re.match(r"(?:stop tracking|remove (?:the )?(?:habit|goal)|delete (?:the )?(?:habit|goal)) (.+)$", t)
    if m:
        return "remove_habit", {"name": m.group(1)}
    if re.fullmatch(r"(?:how (?:are|am) (?:my|i doing (?:on|with) my) (?:habits|goals|streaks)(?: doing)?|"
                    r"(?:habit|goal|streak)s? (?:status|check|check-in|checkin)|"
                    r"(?:what are )?my (?:habits|goals|streaks))(?: today)?", t):
        return "habit_status", {}
    if re.fullmatch(r"(?:weekly|habit|my) (?:habit |goal )?(?:recap|summary|report)|"
                    r"how did my (?:week|habits|goals) go|(?:habit|goal) recap", t):
        return "weekly_recap", {}
    m = re.match(r"(?:add|log) (\d+(?:\.\d+)?|one|a) (?:\w+ )?(?:to|for|on) (?:my |the )?(.+?)(?: goal)?$", t)
    if m and _find(_load()["goals"], m.group(2)):   # not "add 5 minutes to the timer"
        n = 1 if m.group(1) in ("one", "a") else float(m.group(1))
        return "goal_progress", {"name": m.group(2), "amount": n}
    for rx, done in ((_DONE, True), (_SKIP, False)):
        m = rx.match(t)
        if m and _known(m.group(1)):
            args = {"name": m.group(1), "done": done}
            if m.group(2) == "yesterday":
                args["day"] = "yesterday"
            return "habit_check_in", args
    return None


def _known(words):
    """Only treat 'I did X' as a check-in when X is a habit he tracks."""
    return bool(_find(_load()["habits"], words))


# ---------- evening check-in and weekly recap ----------
def due_prompts(now: datetime = None):
    """What to say now, if anything: the evening check-in and, on recap day, the weekly recap."""
    now = now or datetime.now()
    hh, mm = (int(x) for x in getattr(config, "HABIT_CHECKIN_TIME", "21:00").split(":"))
    if (now.hour, now.minute) < (hh, mm):
        return []
    out = []
    with _lock:
        data = _load()
        today = now.date().isoformat()
        if data["habits"] and data["asked"].get("checkin") != today:
            data["asked"]["checkin"] = today
            left = [n for n, h in sorted(data["habits"].items()) if today not in h["days"]]
            if left:
                out.append("Sir, habit check-in. Did you " + _join(left) + " today?")
        recap_day = getattr(config, "HABIT_RECAP_DAY", "sunday").lower()
        if ((data["habits"] or data["goals"]) and now.strftime("%A").lower() == recap_day
                and data["asked"].get("recap") != today):
            data["asked"]["recap"] = today
            out.append(None)  # placeholder: recap is built after saving
        if out:
            _save(data)
    return [weekly_recap(today=now.date()) if x is None else x for x in out]


def _join(items):
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " or " + items[-1]


def start():
    """Background loop for the evening check-in and weekly recap (main.py calls this)."""
    global _started
    if _started or not getattr(config, "HABIT_CHECKINS", True):
        return
    _started = True

    def loop():
        while True:
            try:
                for line in due_prompts():
                    timers.announce(line)
            except Exception as e:
                print(f"[habits] check failed: {e}")
            time.sleep(CHECK_EVERY)
    threading.Thread(target=loop, daemon=True, name="habits").start()


_NAME = {"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]}
SKILLS = [
    {"name": "add_habit", "description": "Start tracking a daily habit ('track a habit: workout').",
     "parameters": _NAME, "run": add_habit},
    {"name": "habit_check_in",
     "description": "Log a habit as done (or skipped with done=false) for today, or day='yesterday'. "
                    "Use when he says he did/skipped a habit. Replies with his streak.",
     "parameters": {"type": "object", "properties": {
         "name": {"type": "string"}, "done": {"type": "boolean"},
         "day": {"type": "string", "description": "'yesterday' or YYYY-MM-DD; default today"}},
         "required": ["name"]},
     "run": check_in},
    {"name": "habit_status", "description": "Today's habits (done or not), streaks and goal progress.",
     "parameters": {"type": "object", "properties": {}}, "run": habit_status},
    {"name": "weekly_recap", "description": "How his habits and goals went over the last 7 days.",
     "parameters": {"type": "object", "properties": {}}, "run": weekly_recap},
    {"name": "add_goal", "description": "Set a goal with an optional numeric target ('read 12 books').",
     "parameters": {"type": "object", "properties": {
         "name": {"type": "string"}, "target": {"type": "number"}, "unit": {"type": "string"}},
         "required": ["name"]},
     "run": add_goal},
    {"name": "goal_progress", "description": "Add to a goal's count (amount, default 1) or set it outright (set).",
     "parameters": {"type": "object", "properties": {
         "name": {"type": "string"}, "amount": {"type": "number"}, "set": {"type": "number"}},
         "required": ["name"]},
     "run": goal_progress},
    {"name": "remove_habit", "description": "Stop tracking a habit or goal.",
     "parameters": _NAME, "run": remove_habit},
]
