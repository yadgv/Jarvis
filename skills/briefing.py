"""Morning briefing: weather, today's calendar, reminders and a few headlines.

Hikari gives it on your first hello of the day ("good morning", "hey Hikari,
hi"...), and any time you ask for it ("brief me", "what's my day look like").
"""
import re
from datetime import datetime, timedelta

import config
from brain import memory

FILE = "briefing.json"
GREETING = re.compile(
    r"^(?:hey |hi |hello |ok |okay |يا )?(?:(?:jarvis|hikari|nour|نور)[ ,]*)?"
    r"(good (morning|afternoon|evening|day)|morning|hi|hello|hey|hiya|yo|what'?s up|sup|howdy|"
    r"salam|salaam|as ?salamu? ?alaikum|assalamu alaikum|salam alaikum|"
    r"السلام عليكم|سلام عليكم|السلام عليكم ورحمة الله|صباح الخير|مساء الخير|مرحبا|اهلا|هلا|هلا والله)"
    r"(?: there)?(?: jarvis| hikari| nour| sir| يا نور| نور)?$")

WEEK = re.compile(r"\b(?:plan (?:out )?my week|weekly (?:review|plan)|review (?:of )?my week|"
                  r"how(?:'s| is| does) my week(?: look(?:ing)?)?|what(?:'s| does) my week look|"
                  r"(?:the |my )week ahead)\b", re.I)


def _section(name, fn):
    try:
        return f"{name}: {fn()}"
    except Exception as e:
        return f"{name}: unavailable ({e})"


def _reminders_today():
    from skills import reminders
    end = datetime.combine(datetime.now().date() + timedelta(days=1), datetime.min.time())
    items = [r for r in reminders._load() if datetime.fromisoformat(r["due"]) < end]
    if not items:
        return "none today"
    return "; ".join(f"{reminders._say(datetime.fromisoformat(r['due']))}: {r['text']}"
                     for r in sorted(items, key=lambda r: r["due"]))


def daily_briefing(a=None):
    from skills import calendar_events, news, weather
    mark_briefed()
    parts = [
        _section("Weather", lambda: weather.get_weather({"days": 1})),
        _section("Calendar today", lambda: calendar_events.get_events({"day": "today"})),
        _section("Reminders", _reminders_today),
        _section("Headlines", lambda: news.get_news({"count": config.BRIEFING_HEADLINES})),
    ]
    if getattr(config, "GMAIL_ADDRESS", None):
        from skills import email_reader
        parts.append(_section("New email", lambda: email_reader.check_email({"count": 5, "days": 1})))
    from skills import study
    cards = study.briefing_line()
    if cards:
        parts.append(f"Study: {cards}")
    from skills import canvas
    due = canvas.briefing_line()
    if due:
        parts.append(f"School: {due}")
    return ("Give a short spoken briefing from this (under about 45 seconds): greet him for the time of "
            "day, then weather, what's on today, reminders, anything due for school, any important new email (who from and what about), "
            "and two or three headlines in a few words each. "
            "Skip anything unavailable or empty.\n" + "\n".join(parts))


def _reminders_week():
    from skills import reminders
    end = datetime.now() + timedelta(days=7)
    items = sorted((r for r in reminders._load() if datetime.fromisoformat(r["due"]) < end), key=lambda r: r["due"])
    return "; ".join(f"{reminders._say(datetime.fromisoformat(r['due']))}: {r['text']}" for r in items) or "none"


def _canvas_week():
    from skills import canvas
    if not canvas.briefing_line():
        return "nothing due soon (or Canvas isn't set up)"
    return canvas.canvas_due({"days": 7})


def weekly_review(a=None):
    """Sunday-style review: the week ahead (calendar, school, reminders, weather), goals and study,
    for the model to turn into a short plan with a suggestion or two (busy days, free gaps, goal steps)."""
    from skills import calendar_events, goals, study, weather
    parts = [
        _section("Calendar next 7 days", lambda: calendar_events.get_events({"day": "today", "days": 7})),
        _section("School due this week", _canvas_week),
        _section("Reminders this week", _reminders_week),
        _section("Goals", goals.list_goals),
        _section("Weather this week", lambda: weather.get_weather({"days": 7})),
    ]
    cards = study.briefing_line()
    if cards:
        parts.append(f"Study: {cards}")
    return ("Give him a short spoken week plan from this (under about 50 seconds): the busiest day and "
            "what's on it, anything due for school, reminders, one next step for each open goal, and the "
            "weather only if it matters (snow, rain on a busy day). End with one or two concrete suggestions "
            "(e.g. a free evening to study for something due, a goal step to put in a free slot) and offer "
            "to add them to the calendar. Skip anything unavailable or empty.\n" + "\n".join(parts))


def mark_briefed(day=None):
    memory._write(FILE, {"date": (day or datetime.now().date()).isoformat()})


def is_first_hello(said: str, now=None) -> bool:
    """True for a plain greeting that's the first since BRIEFING_FROM_HOUR today."""
    if not config.MORNING_BRIEFING:
        return False
    now = now or datetime.now()
    if now.hour < config.BRIEFING_FROM_HOUR:
        return False
    if memory._read(FILE, {}).get("date") == now.date().isoformat():
        return False
    return bool(GREETING.match(said.strip()))


NOTE = ("[This is his first hello today. Reply to the greeting, then call daily_briefing and give him "
        "his briefing.]\n")

SKILLS = [
    {
        "name": "daily_briefing",
        "description": ("Get his daily briefing: weather, today's calendar, reminders and top headlines. "
                        "Use for 'brief me', 'what's my day look like', 'morning briefing'."),
        "parameters": {"type": "object", "properties": {}},
        "run": daily_briefing,
    },
    {
        "name": "weekly_review",
        "description": ("Plan/review his week ahead: calendar, school due, reminders, goals, weather, with "
                        "suggestions. Use for 'plan my week', 'weekly review', 'how's my week looking'."),
        "parameters": {"type": "object", "properties": {}},
        "run": weekly_review,
    },
]
