"""Prayer time reminders. Once a week (or when the saved times run low)
Jarvis fetches the next 8 days of prayer times for HOME_COORDS from the free
Aladhan API and saves them to memory/prayer_times.json, so reminders keep
working offline. A few minutes before each prayer he says so.
"""
import threading
import time
from datetime import datetime, timedelta

import requests

import config
from brain import memory
from skills import timers

FILE = "prayer_times.json"
API = "https://api.aladhan.com/v1/timings/{date}"
PRAYERS = ("Fajr", "Dhuhr", "Asr", "Maghrib", "Isha")
ARABIC = {"Fajr": "الفجر", "Dhuhr": "الظهر", "Asr": "العصر", "Maghrib": "المغرب", "Isha": "العشاء"}
DAYS_AHEAD = 8
REFRESH_EVERY = timedelta(days=7)
CHECK_EVERY = 30  # seconds
LATE_LIMIT = timedelta(minutes=15)  # past this, a missed reminder is skipped
# 2 = ISNA (North America). Others: 3 MWL, 4 Umm al-Qura, 5 Egypt, see aladhan.com.
DEFAULTS = {"on": True, "minutes_before": 10,
            "method": getattr(config, "PRAYER_METHOD", 2), "school": getattr(config, "PRAYER_SCHOOL", 0)}
_lock = threading.Lock()
_started = False


def _load():
    data = memory._read(FILE, {})
    data.setdefault("days", {})
    data.setdefault("said", [])
    data["settings"] = {**DEFAULTS, **data.get("settings", {})}
    return data


def _save(data):
    memory._write(FILE, data)


def _coords():
    if getattr(config, "HOME_COORDS", None):
        return config.HOME_COORDS
    from skills import weather
    place = weather._find_place(config.HOME_CITY)
    return place["latitude"], place["longitude"]


def fetch(today=None):
    """Fetch the next DAYS_AHEAD days of times and save them. Returns how many days."""
    today = today or datetime.now().date()
    with _lock:
        data = _load()
    lat, lon = _coords()
    s = data["settings"]
    days = {}
    for i in range(DAYS_AHEAD):
        d = today + timedelta(days=i)
        r = requests.get(API.format(date=d.strftime("%d-%m-%Y")), timeout=10, params={
            "latitude": lat, "longitude": lon, "method": s["method"], "school": s["school"]})
        r.raise_for_status()
        t = r.json()["data"]["timings"]
        days[d.isoformat()] = {p: t[p][:5] for p in PRAYERS}  # "17:02 (EST)" -> "17:02"
    with _lock:
        data = _load()
        keep = {k: v for k, v in data["days"].items() if k >= (today - timedelta(days=1)).isoformat()}
        data["days"] = {**keep, **days}
        data["fetched"] = datetime.now().isoformat(timespec="minutes")
        _save(data)
    return len(days)


def needs_refresh(now=None):
    now = now or datetime.now()
    data = _load()
    fetched = data.get("fetched")
    if not fetched or now - datetime.fromisoformat(fetched) >= REFRESH_EVERY:
        return True
    ahead = [d for d in data["days"] if d >= now.date().isoformat()]
    return len(ahead) < 2


def _when(day, hhmm):
    return datetime.fromisoformat(f"{day}T{hhmm}")


def _clock(dt):
    hour = dt.strftime("%I").lstrip("0") or "12"
    return f"{hour}:{dt.strftime('%M %p')}"


def check(now=None):
    """Announce any prayer coming up within minutes_before. Returns how many."""
    now = now or datetime.now()
    with _lock:
        data = _load()
        s = data["settings"]
        if not s["on"]:
            return 0
        lead = timedelta(minutes=s["minutes_before"])
        due = []
        for day in (now.date().isoformat(), (now.date() + timedelta(days=1)).isoformat()):
            for p, hhmm in data["days"].get(day, {}).items():
                at = _when(day, hhmm)
                key = f"{day} {p}"
                if key not in data["said"] and at - lead <= now < at - lead + LATE_LIMIT:
                    due.append((at, p))
                    data["said"].append(key)
        if due:
            data["said"] = data["said"][-30:]
            _save(data)
    for at, p in sorted(due):
        timers.announce(reminder_line(p, at, now))
    return len(due)


def reminder_line(p, at, now):
    """What he says before a prayer, in the language he's speaking."""
    from brain import language
    mins = round((at - now).total_seconds() / 60)
    if language.current() == "ar":
        if mins > 0:
            return f"باقي {mins} {'دقائق' if 3 <= mins <= 10 else 'دقيقة'} على صلاة {ARABIC.get(p, p)}."
        return f"حان وقت صلاة {ARABIC.get(p, p)}."
    if mins > 0:
        return f"Sir, {p} is in {mins} minute{'s' * (mins != 1)}, at {_clock(at)}."
    return f"Sir, it's time for {p}."


def next_prayer(now=None):
    """(name, time) of the next prayer from the saved times (no download), or None."""
    now = now or datetime.now()
    days = _load()["days"]
    for day in (now.date().isoformat(), (now.date() + timedelta(days=1)).isoformat()):
        for p, hhmm in sorted(days.get(day, {}).items(), key=lambda kv: kv[1]):
            try:
                at = _when(day, hhmm)
            except ValueError:
                continue
            if at > now:
                return p, at
    return None


def prompt_line(now=None) -> str:
    """For the system prompt, so greetings can mention the next prayer."""
    try:
        nxt = next_prayer(now)
    except Exception:
        return ""
    if not nxt:
        return ""
    p, at = nxt
    return f"Next prayer: {p} ({ARABIC.get(p, p)}) at {_clock(at)}."


def start():
    """Keep times fresh and remind before each prayer (main.py calls this)."""
    global _started
    if _started:
        return
    _started = True

    def loop():
        next_try = datetime.min
        while True:
            try:
                if datetime.now() >= next_try and needs_refresh():
                    try:
                        print(f"[prayer] fetched {fetch()} days of prayer times")
                    except Exception as e:
                        print(f"[prayer] fetch failed: {e}")
                        next_try = datetime.now() + timedelta(hours=1)
                check()
            except Exception as e:
                print(f"[prayer] check failed: {e}")
            time.sleep(CHECK_EVERY)
    threading.Thread(target=loop, daemon=True, name="prayer").start()


def get_prayer_times(a=None):
    a = a or {}
    day = (a.get("date") or datetime.now().date().isoformat()).strip()[:10]
    data = _load()
    times = data["days"].get(day)
    if not times:
        try:
            fetch()
            times = _load()["days"].get(day)
        except Exception as e:
            return f"I couldn't get prayer times: {e}"
    if not times:
        return f"I don't have prayer times for {day}."
    now = datetime.now()
    parts = [f"{p} {_clock(_when(day, t))}" for p, t in times.items()]
    upcoming = [(p, _when(day, t)) for p, t in times.items() if _when(day, t) > now]
    nxt = f" Next is {upcoming[0][0]} at {_clock(upcoming[0][1])}." if upcoming else ""
    return f"Prayer times for {day} in {config.HOME_CITY}: " + ", ".join(parts) + "." + nxt


def set_prayer_reminders(a):
    with _lock:
        data = _load()
        s = data["settings"]
        if "on" in a:
            s["on"] = bool(a["on"])
        if a.get("minutes_before") is not None:
            s["minutes_before"] = max(0, int(a["minutes_before"]))
        method_changed = a.get("method") is not None and int(a["method"]) != s["method"]
        if method_changed:
            s["method"] = int(a["method"])
            data["fetched"] = None  # refetch with the new method
        _save(data)
    if not s["on"]:
        return "Prayer reminders are off."
    return f"Prayer reminders are on, {s['minutes_before']} minutes before each prayer."


SKILLS = [
    {
        "name": "get_prayer_times",
        "description": "Today's (or a given day's) Islamic prayer times at home: Fajr, Dhuhr, Asr, Maghrib, Isha.",
        "parameters": {"type": "object", "properties": {
            "date": {"type": "string", "description": "YYYY-MM-DD; default today"}}},
        "run": get_prayer_times,
    },
    {
        "name": "set_prayer_reminders",
        "description": ("Turn prayer reminders on or off, or change how many minutes before each prayer "
                        "Jarvis reminds him, or the calculation method (Aladhan method number; 2 = ISNA)."),
        "parameters": {"type": "object", "properties": {
            "on": {"type": "boolean"},
            "minutes_before": {"type": "integer"},
            "method": {"type": "integer"}}},
        "run": set_prayer_reminders,
    },
]
