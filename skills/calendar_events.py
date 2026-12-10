"""Read your calendar from a private iCal link (read-only, no sign-in setup).

Google Calendar: Settings > (your calendar) > Integrate calendar >
"Secret address in iCal format". Put it in .env as
    CALENDAR_ICS_URLS=https://calendar.google.com/calendar/ical/.../basic.ics
Several calendars: separate the links with spaces. Outlook and iCloud
calendars have the same kind of link (webcal:// links work too).
"""
import time
from datetime import date, datetime, timedelta

import requests

import config

try:
    import icalendar
    import recurring_ical_events
except ImportError:
    icalendar = recurring_ical_events = None

_cache = {}  # url -> (fetched_at, Calendar)
CACHE_SECONDS = 300


def _https(url):
    """Apple and others hand out webcal:// links; they're plain HTTPS underneath."""
    if url.lower().startswith("webcal://"):
        return "https://" + url[len("webcal://"):]
    return url


def _calendars():
    for url in map(_https, config.CALENDAR_ICS_URLS):
        hit = _cache.get(url)
        if hit and time.time() - hit[0] < CACHE_SECONDS:
            yield hit[1]
            continue
        r = requests.get(url, timeout=15)
        r.raise_for_status()
        cal = icalendar.Calendar.from_ical(r.content)
        _cache[url] = (time.time(), cal)
        yield cal


def _parse_day(text):
    text = (text or "today").strip().lower()
    today = date.today()
    if text == "today":
        return today
    if text == "tomorrow":
        return today + timedelta(days=1)
    if text == "yesterday":
        return today - timedelta(days=1)
    return date.fromisoformat(text)


def _local(dt):
    """Event time as a local, timezone-free datetime (all-day events -> midnight)."""
    if not isinstance(dt, datetime):
        return datetime.combine(dt, datetime.min.time())
    return dt.astimezone().replace(tzinfo=None) if dt.tzinfo else dt


def _say_time(dt):
    hour = dt.strftime("%I").lstrip("0") or "12"
    return f"{hour}:{dt.strftime('%M %p')}" if dt.minute else f"{hour} {dt.strftime('%p')}"


def _icloud_signed_in():
    return bool(getattr(config, "ICLOUD_USERNAME", None) and getattr(config, "ICLOUD_APP_PASSWORD", None))


def _sources(start, end):
    """(calendar name, Calendar) pairs. With an iCloud sign-in: every iCloud
    calendar (one per class etc.). Otherwise, or if iCloud fails: the iCal links."""
    if _icloud_signed_in():
        key = ("icloud", start, end)
        hit = _cache.get(key)
        if hit and time.time() - hit[0] < CACHE_SECONDS:
            return hit[1]
        try:
            from skills import icloud_calendar
            found = [(name, icalendar.Calendar.from_ical(text))
                     for name, text in icloud_calendar.read_events(start, end)]
            _cache[key] = (time.time(), found)
            return found
        except Exception as e:
            print(f"[calendar] couldn't read iCloud ({e}); using the iCal link")
    return [("", cal) for cal in _calendars()]


def events_between(start, end):
    """[(begin, all_day, finish, title, where)] from every connected calendar, local times."""
    events, seen = [], set()
    sources = _sources(start, end)
    several = len({name for name, _ in sources}) > 1
    for cal_name, cal in sources:
        for ev in recurring_ical_events.of(cal).between(start, end):
            begin = ev.get("DTSTART").dt
            finish = ev.get("DTEND").dt if ev.get("DTEND") else begin
            all_day = not isinstance(begin, datetime)
            title = str(ev.get("SUMMARY", "(no title)"))
            if (title, str(begin)) in seen:  # same event from two sources
                continue
            seen.add((title, str(begin)))
            if several and cal_name and cal_name.lower() not in title.lower():
                title = f"{title} ({cal_name})"
            events.append((_local(begin), all_day, _local(finish), title,
                           str(ev.get("LOCATION", "") or "")))
    return events


def free_slots(events, day, minutes=60, start_hour=9, end_hour=21, now=None):
    """Gaps of at least `minutes` on `day` between start_hour and end_hour (all-day events don't block)."""
    lo = datetime.combine(day, datetime.min.time()).replace(hour=start_hour)
    hi = datetime.combine(day, datetime.min.time()) + timedelta(hours=min(end_hour, 24))
    if now and now > lo:
        lo = now.replace(second=0, microsecond=0)
    busy = sorted((b, f) for b, all_day, f, *_ in events if not all_day and f > lo and b < hi)
    slots, cursor = [], lo
    for b, f in busy:
        if (b - cursor).total_seconds() >= minutes * 60:
            slots.append((cursor, b))
        cursor = max(cursor, f)
    if (hi - cursor).total_seconds() >= minutes * 60:
        slots.append((cursor, hi))
    return slots


def find_free_time(a):
    """'When am I free on Thursday?' / 'find me 2 hours for the gym this week'."""
    if not config.CALENDAR_ICS_URLS and not _icloud_signed_in():
        return "No calendar is connected."
    if icalendar is None:
        return "Calendar support isn't installed. Run: pip install icalendar recurring-ical-events"
    try:
        first = _parse_day(a.get("day"))
    except ValueError:
        return "Give the day as today, tomorrow or YYYY-MM-DD."
    days = max(1, min(7, int(a.get("days") or 1)))
    minutes = max(15, int(a.get("minutes") or 60))
    lo, hi = int(a.get("from_hour") or 9), int(a.get("to_hour") or 21)
    events = events_between(first, first + timedelta(days=days))
    lines, now = [], datetime.now()
    for i in range(days):
        day = first + timedelta(days=i)
        slots = free_slots([e for e in events if e[0].date() == day or e[2].date() == day], day, minutes, lo, hi,
                           now if day == now.date() else None)
        if slots:
            lines.append(day.strftime("%A %d %B") + ": " + ", ".join(
                f"{_say_time(b)} to {_say_time(f)}" for b, f in slots[:4]))
    if not lines:
        return f"No free {minutes}-minute gap between {lo}:00 and {hi}:00 then."
    return "Free:\n" + "\n".join(lines)


def get_events(a):
    if not config.CALENDAR_ICS_URLS and not _icloud_signed_in():
        return ("No calendar is connected. Tell the user to add CALENDAR_ICS_URLS (their calendar's "
                "secret iCal address) to the .env file.")
    if icalendar is None:
        return "Calendar support isn't installed. Run: pip install icalendar recurring-ical-events"
    try:
        start = _parse_day(a.get("day"))
    except ValueError:
        return "Give the day as today, tomorrow or YYYY-MM-DD."
    days = max(1, min(14, int(a.get("days", 1))))
    end = start + timedelta(days=days)

    events = events_between(start, end)
    if not events:
        return f"No events from {start.isoformat()} for {days} day(s)."

    events.sort(key=lambda e: (e[0], not e[1]))
    lines, current = [], None
    for begin, all_day, finish, title, where in events:
        day = begin.date()
        if days > 1 and day != current:
            lines.append(day.strftime("%A %d %B") + ":")
            current = day
        when = "all day" if all_day else f"{_say_time(begin)} to {_say_time(finish)}"
        lines.append(f"- {when}: {title}" + (f" at {where}" if where else ""))
    return "\n".join(lines)


SKILLS = [
    {
        "name": "get_calendar_events",
        "description": (
            "Read the user's calendar (all his calendars, e.g. one per class, with the calendar name "
            "in brackets): what's on today, tomorrow, a given date, or the coming days. Read-only."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "day": {"type": "string", "description": "today, tomorrow, or YYYY-MM-DD (default today)"},
                "days": {"type": "integer", "description": "How many days from that day, 1-14 (default 1)"},
            },
        },
        "run": get_events,
    },
    {
        "name": "find_free_time",
        "description": ("When he's free: open gaps in his calendar on a day or over the coming days, at least "
                        "`minutes` long, between from_hour and to_hour (default 9 to 21). For planning events, "
                        "study blocks or 'find me 2 hours for X this week'."),
        "parameters": {
            "type": "object",
            "properties": {
                "day": {"type": "string", "description": "today, tomorrow or YYYY-MM-DD (default today)"},
                "days": {"type": "integer", "description": "how many days to look over, 1-7"},
                "minutes": {"type": "integer", "description": "the gap he needs (default 60)"},
                "from_hour": {"type": "integer"},
                "to_hour": {"type": "integer"},
            },
        },
        "run": find_free_time,
    },
]
