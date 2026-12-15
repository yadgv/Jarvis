"""Weekly review: how the week went and what's coming, every Sunday evening.

    "Weekly review" / "how did my week go?" / "review my week"

Gathers, for free (no model): how much he used Hikari and for what (jarvis.log),
habits and goals, flashcards due, next week's calendar and what's due on Canvas.
On demand the model turns it into a short spoken review. Every Sunday at
WEEKLY_REVIEW_HOUR the plain version goes to his phone (Telegram), once a week.
"""
import re
import threading
import time
from collections import Counter
from datetime import datetime, timedelta

import config
from brain import memory

FILE = "weekly_review.json"
# "plan my week", "weekly review", "how did my week go": skills.route runs weekly_review directly.
WEEK = re.compile(r"\b(?:plan (?:out )?my week|weekly (?:review|plan)|review (?:of )?(?:my|the|this) week|"
                  r"how(?:'s| is| does| did| was) my week(?: look(?:ing)?| go)?|what(?:'s| does) my week look|"
                  r"(?:the |my )week ahead|my week went)\b", re.I)
_started = False
# Tool names spoken as plain words in the review.
NICE = {"set_timer": "timers", "set_reminder": "reminders", "play_music": "music", "get_weather": "weather",
        "open_app": "opening apps", "quiz_me": "quizzes", "pomodoro": "focus sessions", "canvas_due": "Canvas",
        "make_document": "documents", "read_screen": "reading the screen", "check_email": "email",
        "web_search": "web searches", "calculate": "maths", "get_calendar_events": "calendar"}


def _section(name, fn):
    try:
        out = fn()
        return f"{name}: {out}" if out else ""
    except Exception as e:  # noqa: BLE001
        print(f"[weekly review] {name}: {e}")
        return ""


def usage(today=None, events_for=None):
    """'Used Hikari 5 of 7 days, 83 requests; most: timers (12), music (9)'."""
    if events_for is None:
        from skills import recap
        events_for = recap.day_events
    today = today or datetime.now().date()
    days, asked, tools = 0, 0, Counter()
    for i in range(7):
        events = events_for(today - timedelta(days=i))
        if events:
            days += 1
        for _, kind, text in events:
            if kind == "asked":
                asked += 1
            elif kind == "did":
                tools[text.split(" ", 1)[0]] += 1
    if not days:
        return ""
    top = ", ".join(f"{NICE.get(n, n.replace('_', ' '))} ({c})" for n, c in tools.most_common(4))
    return f"used Hikari {days} of 7 days, {asked} requests" + (f"; most used: {top}" if top else "")


def gather():
    from skills import goals, habits, school, screen_time, study
    parts = [
        _section("This week with Hikari", usage),
        _section("Habits", lambda: "" if habits.weekly_recap().startswith("You're not") else habits.weekly_recap()),
        _section("Goals", lambda: "" if goals.list_goals() == "No open goals." else goals.list_goals()),
        _section("Study time", school.week_line),
        _section("Screen time", screen_time.week_line),
        _section("Flashcards due", lambda: str(study.due_count()) if study.due_count() else ""),
        _section("Due on Canvas this week", _canvas_week),
        _section("Next 7 days on the calendar", _next_week),
        _section("Reminders this week", _reminders_week),
        _section("Weather this week", lambda: _weather_week()),
    ]
    return [p for p in parts if p]


def _canvas_week():
    from skills import canvas
    if not (canvas.feed_url() or canvas.base_url()):
        return ""
    out = canvas.canvas_due({"days": 7})
    return "" if out.startswith(("Nothing", "Couldn't", "He isn't", "Canvas isn't")) else out


def _reminders_week():
    from skills import reminders
    end = datetime.now() + timedelta(days=7)
    items = sorted((r for r in reminders._load() if datetime.fromisoformat(r["due"]) < end), key=lambda r: r["due"])
    return "; ".join(f"{reminders._say(datetime.fromisoformat(r['due']))}: {r['text']}" for r in items)


def _weather_week():
    from skills import weather
    return weather.get_weather({"days": 7})


def _next_week():
    from skills import calendar_events
    out = calendar_events.get_events({"day": "today", "days": 7})
    if out.startswith(("No calendar", "Calendar support", "No events")):
        return ""
    return out[:1500]


def weekly_review(a=None):
    parts = gather()
    if not parts:
        return "There isn't enough from this week to review yet."
    return ("Give him a short spoken weekly review and plan from this (under about 50 seconds): one or two wins "
            "and what slipped (if he asked how his week went), the busiest day ahead and what's on it, anything due "
            "for school, reminders, one next step for each open goal, the weather only if it matters. End with one "
            "or two concrete suggestions (a free evening to study for something due, a goal step in a free slot) "
            "and offer to add them to the calendar. Skip anything empty.\n" + "\n".join(parts))


def _week_key(now):
    y, w, _ = now.isocalendar()
    return f"{y}-W{w:02d}"


def due(now=None):
    """True once on Sunday from WEEKLY_REVIEW_HOUR (or a later day that week if the PC was off)."""
    now = now or datetime.now()
    if not getattr(config, "WEEKLY_REVIEW", True):
        return False
    if now.weekday() != 6 or now.hour < int(getattr(config, "WEEKLY_REVIEW_HOUR", 19)):
        return False
    return memory._read(FILE, {}).get("week") != _week_key(now)


def send(now=None):
    now = now or datetime.now()
    memory._write(FILE, {"week": _week_key(now)})
    parts = gather()
    if not parts:
        return False
    text = "Your weekly review, sir.\n\n" + "\n\n".join(parts) + "\n\nSay 'weekly review' to talk it through."
    try:
        import telegram_bot
        if telegram_bot.notify(text):
            return True
    except Exception as e:  # noqa: BLE001
        print(f"[weekly review] phone: {e}")
    from skills import timers
    timers.announce("Your weekly review is ready, sir. Say 'weekly review' when you want it.")
    return True


def start():
    global _started
    if _started:
        return
    _started = True

    def loop():
        while True:
            try:
                if due():
                    send()
            except Exception as e:  # noqa: BLE001
                print(f"[weekly review] {e}")
            time.sleep(900)
    threading.Thread(target=loop, daemon=True, name="weekly-review").start()


SKILLS = [
    {"name": "weekly_review",
     "description": ("Weekly review: 'how did my week go?', 'review my week': habits, goals, how he used Hikari, "
                     "flashcards due, what's due on Canvas and next week's calendar."),
     "parameters": {"type": "object", "properties": {}},
     "run": weekly_review},
]
