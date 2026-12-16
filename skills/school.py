"""School helpers on top of Canvas and study mode.

    "When's my next exam?" / "How long until my chem midterm?"   exam countdown (Canvas, next 60 days)
    "How much did I study this week?"                             focus minutes from Pomodoro sessions
    Every evening at SCHOOL_HEADSUP_HOUR: what's due tomorrow, spoken and to his phone (once a day)

All free: Canvas's own calendar feed or API (skills/canvas.py) and the study log
(skills/study.py). No model needed.
"""
import re
import threading
import time
from datetime import date, datetime, timedelta

import config
from brain import memory

STATE = "school_headsup.json"
EXAM = re.compile(r"\b(?:exam|midterm|mid-term|final|test|quiz|assessment|evaluation)s?\b", re.I)
_started = False


def _canvas_ready():
    from skills import canvas
    return bool(canvas.feed_url() or canvas.base_url())


def _days_word(dt, now):
    d = (dt.date() - now.date()).days
    if d <= 0:
        return "today"
    if d == 1:
        return "tomorrow"
    return f"in {d} days"


def _when(dt):
    return dt.strftime("%a %b %d at %I:%M %p").replace(" 0", " ").replace(":00 ", " ")


def exams(items, subject=""):
    """Only the tests/exams/quizzes from Canvas items [(dt, name, course)], optionally for one subject."""
    words = [w for w in re.findall(r"[a-z0-9]+", (subject or "").lower()) if w not in ("my", "the", "next", "exam",
                                                                                      "test", "midterm", "final")]
    out = []
    for dt, name, course in items:
        if not EXAM.search(name):
            continue
        text = f"{name} {course}".lower()
        if words and not any(w in text for w in words):
            continue
        out.append((dt, name, course))
    return out


def exam_countdown(a=None, items=None, now=None):
    a = a or {}
    now = now or datetime.now()
    if items is None:
        if not _canvas_ready():
            return ("Canvas isn't set up. Ask him for the Canvas calendar feed link (Canvas > Calendar > "
                    "Calendar Feed) and call canvas_setup.")
        from skills import canvas
        try:
            items = canvas.due_list(int(a.get("days") or 60))
        except Exception as e:  # noqa: BLE001
            return f"Couldn't read Canvas: {e}"
    found = exams(items, a.get("subject", ""))
    if not found:
        what = f" for {a['subject']}" if a.get("subject") else ""
        return f"No tests or exams{what} on Canvas in the next {int(a.get('days') or 60)} days."
    lines = [f"{name}" + (f" ({course})" if course else "") + f" {_days_word(dt, now)}, {_when(dt)}"
             for dt, name, course in found[:4]]
    return "Coming up: " + "; ".join(lines) + ". Offer to plan study time before the nearest one."


def study_stats(a=None, today=None):
    a = a or {}
    from skills import study
    log = memory._read(study.STUDY_LOG, {})
    if not isinstance(log, dict):
        log = {}
    today = today or date.today()
    period = str(a.get("period") or "week").lower()
    n = 1 if period == "today" else 30 if period == "month" else 7
    days = [(today - timedelta(days=i)) for i in range(n)]
    mins = [(d, float(log.get(d.isoformat(), 0))) for d in days]
    total = sum(m for _, m in mins)
    when = {"today": "today", "month": "in the last 30 days"}.get(period, "in the last 7 days")
    if total < 1:
        return f"No focus sessions logged {when}. (Study time counts Pomodoro sessions: 'study for an hour'.)"
    out = f"{_hm(total)} of focused study {when}"
    if n > 1:
        best = max(mins, key=lambda dm: dm[1])
        active = sum(1 for _, m in mins if m >= 1)
        out += f", on {active} day{'s' * (active != 1)}; best day {best[0].strftime('%A')} ({_hm(best[1])})"
    return out + "."


def _hm(minutes):
    m = int(round(minutes))
    if m < 60:
        return f"{m} min"
    h, m = divmod(m, 60)
    return f"{h} h" + (f" {m} min" if m else "")


def week_line():
    """For the weekly review."""
    out = study_stats({"period": "week"})
    return "" if out.startswith("No focus") else out.rstrip(".")


def headsup(items, now=None):
    """Tonight's line: what's due by the end of tomorrow, or ''."""
    now = now or datetime.now()
    end = datetime.combine(now.date() + timedelta(days=1), datetime.max.time())
    soon = [(dt, name, course) for dt, name, course in items if now <= dt <= end]
    if not soon:
        return ""
    parts = [f"{name}" + (f" ({course})" if course else "") + f" {_days_word(dt, now)} at "
             + dt.strftime("%I:%M %p").lstrip("0") for dt, name, course in soon[:4]]
    return "Heads up, sir. Due soon on Canvas: " + "; ".join(parts) + "."


def due(now=None):
    now = now or datetime.now()
    hour = int(getattr(config, "SCHOOL_HEADSUP_HOUR", 18) or 0)
    if not hour or now.hour < hour:
        return False
    return memory._read(STATE, {}).get("day") != now.date().isoformat()


def send(now=None):
    now = now or datetime.now()
    memory._write(STATE, {"day": now.date().isoformat()})
    from skills import canvas
    line = headsup(canvas.due_list(2), now)
    if not line:
        return False
    try:
        import telegram_bot
        telegram_bot.notify(line)
    except Exception as e:  # noqa: BLE001
        print(f"[school] phone: {e}")
    from skills import timers
    timers.announce(line)
    return True


def start():
    global _started
    if _started:
        return
    _started = True

    def loop():
        while True:
            try:
                if _canvas_ready() and due():
                    send()
            except Exception as e:  # noqa: BLE001
                print(f"[school] heads-up failed: {type(e).__name__}: {e}")
            time.sleep(900)
    threading.Thread(target=loop, daemon=True, name="school-headsup").start()


SKILLS = [
    {"name": "exam_countdown",
     "description": ("Upcoming tests, quizzes, midterms and exams from Canvas with how many days are left: "
                     "'when's my next exam?', 'how long until my chem midterm?'."),
     "parameters": {"type": "object", "properties": {
         "subject": {"type": "string", "description": "class or word to filter by, e.g. 'chem'"},
         "days": {"type": "integer", "description": "how far ahead to look (default 60)"}}},
     "run": exam_countdown},
    {"name": "study_stats",
     "description": "How much he studied (focused Pomodoro time): today, this week or this month, best day.",
     "parameters": {"type": "object", "properties": {
         "period": {"type": "string", "enum": ["today", "week", "month"]}}},
     "run": study_stats},
]
