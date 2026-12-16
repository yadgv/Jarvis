"""'Right now' context for the brain (like Alexa+/Gemini personal context): his next calendar
event today, the weather at home and running timers, in one short line of the system prompt.
So "should I leave?", "do I need a coat?" or "am I free?" get answered from facts, and the
model can mention the 5:30 gym unprompted when it matters.

Never slows a turn: calendar and weather are read in a background thread and cached
(calendar 10 min, weather 30 min); a turn uses whatever is cached (nothing the first time).
config.SITUATION_CONTEXT = False turns it off."""
import threading
import time
from datetime import datetime, timedelta

import config

CAL_EVERY = 10 * 60
WEATHER_EVERY = 30 * 60
_cache = {"cal": (0.0, None), "weather": (0.0, None)}
_busy = set()
_lock = threading.Lock()

NOTE = ("Use this only when it helps (leaving time, clothes, clashes); never recite it unasked.")


def _clock(dt):
    return dt.strftime("%I:%M %p").lstrip("0")


def _until(minutes):
    if minutes < 60:
        return f"in {minutes} min"
    h, m = divmod(minutes, 60)
    return f"in {h} h" + (f" {m} min" if m >= 10 else "")


def _naive(dt):
    """Local time with no timezone attached (aware times are converted to local first)."""
    if isinstance(dt, datetime) and dt.tzinfo:
        return dt.astimezone().replace(tzinfo=None)
    return dt


def next_event(events, now=None):
    """The next timed (not all-day) event that hasn't ended, as a short phrase. events: the
    tuples from calendar_events.events_between."""
    now = _naive(now or datetime.now())
    # calendar_events gives local times without a timezone; Dec 15 log: comparing them with an aware
    # "now" failed every time ("can't compare offset-naive and offset-aware datetimes").
    events = [(_naive(e[0]), e[1], _naive(e[2])) + tuple(e[3:]) for e in events]
    timed = sorted((e for e in events if not e[1] and e[2] > now), key=lambda e: e[0])
    if not timed:
        return ""
    begin, _, finish, title, where = timed[0][:5]
    place = f" at {where.splitlines()[0][:40]}" if where else ""
    if begin <= now:
        return f"now: {title}{place} until {_clock(finish)}"
    mins = int((begin - now).total_seconds() // 60)
    return f"next event: {title} at {_clock(begin)} ({_until(mins)}){place}"


def _read_cal():
    from skills import calendar_events
    now = datetime.now().astimezone()
    end = now.replace(hour=23, minute=59, second=0, microsecond=0)
    if end - now < timedelta(hours=3):
        end = now + timedelta(hours=3)   # late evening: still see the first thing tomorrow early
    return next_event(calendar_events.events_between(now - timedelta(hours=4), end), now)


def _read_weather():
    from skills import weather
    text = str(weather.get_weather({}))
    # "Courtice. Now: -3°C (...), light snow, wind 20 km/h. 2026-12-15: snow, high ..." -> now + today
    if "Now:" not in text:
        return ""
    now = text.split("Now:", 1)[1].strip().split(". ")
    return ("weather now: " + now[0] + (f"; today {now[1].split(': ', 1)[-1]}" if len(now) > 1 else ""))[:170]


def _refresh(kind, fn):
    try:
        value = fn()
    except Exception as e:
        print(f"[situation] {kind} not read: {str(e)[:100]}")
        value = None
    with _lock:
        _cache[kind] = (time.monotonic(), value)
        _busy.discard(kind)


def _get(kind, fn, every):
    with _lock:
        stamp, value = _cache[kind]
        stale = not stamp or time.monotonic() - stamp > every
        if stale and kind not in _busy:
            _busy.add(kind)
            threading.Thread(target=_refresh, args=(kind, fn), daemon=True).start()
    return value or ""


def _timers():
    try:
        from skills import timers
        text = timers.list_timers()
    except Exception:
        return ""
    return "" if text.startswith("No timers") else "timers: " + text[:160]


def prompt_line() -> str:
    """One line for the system prompt, or "" when there's nothing (or it's turned off)."""
    if not getattr(config, "SITUATION_CONTEXT", True):
        return ""
    bits = [_get("cal", _read_cal, CAL_EVERY), _get("weather", _read_weather, WEATHER_EVERY), _timers()]
    bits = [b for b in bits if b]
    return ("\nRight now (" + NOTE + "): " + "; ".join(bits) + ".") if bits else ""
