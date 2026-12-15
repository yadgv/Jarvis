"""Sensible times and travel time for anything Hikari puts on the calendar (PC and room hub).

Shared by skills/icloud_calendar.py (PC) and hub/hub_tasks.py + hub/autonomy.py (Nano), so it
stays Python 3.8 and stdlib + requests.

Places come from .env (the PC sends them to the hub):
    HOME_ADDRESS=12 Example St, Courtice, ON        (default: HOME_CITY)
    SCHOOL_ADDRESS=...   WORK_ADDRESS=...
    PLACES=Gym=GoodLife Fitness, Bowmanville; Mosque=...; Grandma=...
An event's place is found from its location, else from a place name in its title
("Gym", "Work", "Mosque"). Addresses are looked up once on OpenStreetMap (Nominatim)
and drive times come from the free OSRM router; both are cached, and a straight-line
guess is used when they can't be reached.

Times: nothing flexible goes outside SCHEDULE_HOURS (weekdays, default 08:00-22:00) or
SCHEDULE_WEEKEND_HOURS (default 10:00-22:00); SCHEDULE_BUFFER_MIN (10) is kept between
things, prayer times stay free (SCHEDULE_PRAYERS=1), and when two things are in different
places the drive between them is kept free too.
"""
import json
import math
import os
import re
import sys
import threading
from datetime import datetime, timedelta

ROOT = os.path.dirname(os.path.abspath(__file__))
UA = {"User-Agent": "Hikari-home-assistant/1.0 (personal use)"}
_lock = threading.Lock()
_cache = None
_cache_at = ""


def _cache_path():
    folder = getattr(sys.modules.get("config"), "MEMORY_DIR", "")  # PC only; the hub never loads config.py
    if not folder or not os.path.isdir(folder):
        folder = os.path.join(os.path.expanduser("~"), ".jarvis-hub")
    return os.path.join(folder, "places_cache.json")
PRAYER_MINUTES = 15
NEAR_MINUTES = 5  # trips shorter than this don't get a travel block


def _setting(keys, name, default=""):
    v = (keys or {}).get(name)
    if v in (None, ""):
        v = {"HOME_ADDRESS": os.getenv("HOME_ADDRESS"), "SCHOOL_ADDRESS": os.getenv("SCHOOL_ADDRESS"),
             "WORK_ADDRESS": os.getenv("WORK_ADDRESS"), "PLACES": os.getenv("PLACES"),
             "TRAVEL_MODE": os.getenv("TRAVEL_MODE"), "TRAVEL_BLOCKS": os.getenv("TRAVEL_BLOCKS"),
             "SCHEDULE_HOURS": os.getenv("SCHEDULE_HOURS"),
             "SCHEDULE_WEEKEND_HOURS": os.getenv("SCHEDULE_WEEKEND_HOURS"),
             "SCHEDULE_BUFFER_MIN": os.getenv("SCHEDULE_BUFFER_MIN"),
             "SCHEDULE_PRAYERS": os.getenv("SCHEDULE_PRAYERS")}.get(name)
    return default if v in (None, "") else str(v).strip()


def _home_default():
    return getattr(sys.modules.get("config"), "HOME_CITY", "") or "Courtice, Ontario"


# ---------------------------------------------------------------- places

def places(keys=None):
    """{name (lower): address}. home/school/work plus PLACES."""
    out = {"home": _setting(keys, "HOME_ADDRESS") or _home_default()}
    for name in ("school", "work"):
        addr = _setting(keys, name.upper() + "_ADDRESS")
        if addr:
            out[name] = addr
    for part in re.split(r"[;\n|]", _setting(keys, "PLACES")):
        if "=" in part:
            name, addr = part.split("=", 1)
            if name.strip() and addr.strip():
                out[name.strip().lower()] = addr.strip()
    return out


ALIASES = {"school": r"school|class|lecture|lab|tutorial|exam|campus|uni|university|college",
           "work": r"work|shift|office", "home": r"home|house"}


def place_of(title="", where="", keys=None):
    """The address an event happens at, or "" (unknown = assume no travel)."""
    known = places(keys)
    where = (where or "").strip()
    for text in (where, title or ""):
        low = text.lower()
        for name, addr in known.items():
            if re.search(r"\b" + re.escape(name) + r"\b", low):
                return addr
        for name, pat in ALIASES.items():
            if name in known and re.search(r"\b(?:" + pat + r")\b", low):
                return known[name]
    if where and not re.match(r"^(?:https?://|zoom|teams|online|virtual|meet\.)", where, re.I):
        return where
    return ""


def _load_cache():
    global _cache, _cache_at
    path = _cache_path()
    if _cache is None or path != _cache_at:
        _cache_at = path
        try:
            with open(path, encoding="utf-8") as f:
                _cache = json.load(f)
        except (OSError, ValueError):
            _cache = {}
        _cache.setdefault("geo", {})
        _cache.setdefault("trip", {})
    return _cache


def _save_cache():
    try:
        os.makedirs(os.path.dirname(_cache_at), exist_ok=True)
        with open(_cache_at, "w", encoding="utf-8") as f:
            json.dump(_cache, f)
    except OSError:
        pass


def geocode(address, get=None):
    """(lat, lon) of an address via OpenStreetMap Nominatim, cached. None if not found."""
    key = " ".join((address or "").lower().split())
    if not key:
        return None
    with _lock:
        c = _load_cache()
        if key in c["geo"]:
            return tuple(c["geo"][key]) if c["geo"][key] else None
    if get is None:
        import requests
        get = requests.get
    try:
        r = get("https://nominatim.openstreetmap.org/search", params={"q": address, "format": "json", "limit": 1},
                headers=UA, timeout=8)
        hits = r.json()
        found = (float(hits[0]["lat"]), float(hits[0]["lon"])) if hits else None
    except Exception:
        return None  # not cached: try again next time
    with _lock:
        _load_cache()["geo"][key] = list(found) if found else None
        _save_cache()
    return found


def _km(a, b):
    lat1, lon1, lat2, lon2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


SPEED = {"walking": 5, "cycling": 15, "transit": 22, "driving": 45}  # km/h for the straight-line guess


def travel_minutes(a, b, keys=None, get=None):
    """Minutes from address a to address b (door to door, rounded up to 5). 0 = same place or unknown."""
    if not a or not b or " ".join(a.lower().split()) == " ".join(b.lower().split()):
        return 0
    mode = _setting(keys, "TRAVEL_MODE", "driving").lower()
    key = "{}|{}|{}".format(mode, " ".join(a.lower().split()), " ".join(b.lower().split()))
    with _lock:
        hit = _load_cache()["trip"].get(key)
    if hit is not None:
        return hit
    pa, pb = geocode(a, get), geocode(b, get)
    if not pa or not pb:
        return 0
    minutes = None
    if mode in ("driving", "transit"):
        if get is None:
            import requests
            get = requests.get
        try:
            r = get("https://router.project-osrm.org/route/v1/driving/{},{};{},{}".format(pa[1], pa[0], pb[1], pb[0]),
                    params={"overview": "false"}, headers=UA, timeout=8)
            secs = r.json()["routes"][0]["duration"]
            minutes = secs / 60 * (1.8 if mode == "transit" else 1.2) + 4  # traffic + parking/walking in
        except Exception:
            minutes = None
    if minutes is None:
        minutes = _km(pa, pb) * 1.3 / SPEED.get(mode, 45) * 60 + 4
    minutes = int(math.ceil(minutes / 5.0) * 5)
    with _lock:
        _load_cache()["trip"][key] = minutes
        _save_cache()
    return minutes


# ---------------------------------------------------------------- times

def _hours(text, default):
    m = re.match(r"^\s*(\d{1,2})(?::(\d\d))?\s*-\s*(\d{1,2})(?::(\d\d))?\s*$", text or "")
    if not m:
        return default
    return (int(m.group(1)) * 60 + int(m.group(2) or 0), int(m.group(3)) * 60 + int(m.group(4) or 0))


def day_window(day, keys=None):
    """(first, last) datetimes on `day` that flexible things may use."""
    if day.weekday() >= 5:
        lo, hi = _hours(_setting(keys, "SCHEDULE_WEEKEND_HOURS"), (10 * 60, 22 * 60))
    else:
        lo, hi = _hours(_setting(keys, "SCHEDULE_HOURS"), (8 * 60, 22 * 60))
    base = datetime(day.year, day.month, day.day)
    return base + timedelta(minutes=lo), base + timedelta(minutes=min(hi, 24 * 60))


def buffer_minutes(keys=None):
    try:
        return max(0, int(_setting(keys, "SCHEDULE_BUFFER_MIN", "10")))
    except ValueError:
        return 10


def sensible(start, end, keys=None):
    """"" if start-end is a reasonable time for something flexible, else why not (e.g. "it's 2 AM")."""
    lo, hi = day_window(start.date(), keys)
    if start < lo:
        return "{} is too early (your day starts {})".format(_clock(start), _clock(lo))
    if end > hi:
        return "it would end at {}, after {}".format(_clock(end), _clock(hi))
    return ""


def _clock(t):
    return t.strftime("%I:%M %p").lstrip("0")


def prayer_blocks(times, day):
    """[(start, end)] keeping each prayer time free. times: {"Fajr": "05:59", ...} or None."""
    out = []
    for hhmm in (times or {}).values():
        try:
            h, m = map(int, str(hhmm)[:5].split(":"))
        except ValueError:
            continue
        at = datetime(day.year, day.month, day.day, h, m)
        out.append((at, at + timedelta(minutes=PRAYER_MINUTES)))
    return out


def _norm(e):
    """Event as {"start", "end", "all_day", "title", "where"} from a hub dict or a PC tuple."""
    if isinstance(e, dict):
        return e
    begin, all_day, finish, title = e[0], e[1], e[2], e[3]
    return {"start": begin, "end": finish, "all_day": all_day, "title": title, "where": e[4] if len(e) > 4 else ""}


def _naive(t):
    return t.astimezone().replace(tzinfo=None) if getattr(t, "tzinfo", None) else t


def find_slot(events, day, minutes, keys=None, place="", earliest=None, latest=None, now=None,
              extra_busy=(), travel=None, step=15):
    """First start on `day` where `minutes` fit with buffers, prayer/extra busy times and travel to/from
    the events around it (and from home first thing). None if nothing fits.
    travel(a, b) -> minutes (default: travel_minutes with keys)."""
    travel = travel or (lambda a, b: travel_minutes(a, b, keys))
    home = places(keys)["home"]
    lo, hi = day_window(day, keys)
    if earliest:
        lo = max(lo, earliest)
    if latest:
        hi = min(hi, latest)
    if now:
        soon = _naive(now) + timedelta(minutes=30)
        if soon > lo:
            lo = soon
    lo = lo.replace(second=0, microsecond=0)
    if lo.minute % step:
        lo += timedelta(minutes=step - lo.minute % step)
    buf = timedelta(minutes=buffer_minutes(keys))
    evs = []
    for e in events:
        e = _norm(e)
        if e.get("all_day"):
            continue
        s, f = _naive(e["start"]), _naive(e["end"])
        if s.date() <= day <= f.date():
            evs.append((s, f, place_of(e.get("title", ""), e.get("where", ""), keys)))
    evs.sort(key=lambda x: x[0])
    busy = [(s, f) for s, f, _ in evs] + [(_naive(s), _naive(f)) for s, f in extra_busy]
    dur = timedelta(minutes=minutes)
    t = lo
    while t + dur <= hi:
        end = t + dur
        before = [x for x in evs if x[1] <= t]
        after = [x for x in evs if x[0] >= end]
        prev_place = before[-1][2] if before else home
        next_place = after[0][2] if after else home
        need_in = timedelta(minutes=travel(prev_place or home, place) if place else 0)
        need_out = timedelta(minutes=travel(place, next_place or home) if place else 0)
        ok = not any(s < end + buf and f > t - buf for s, f in busy)
        if ok and before and before[-1][1] + buf + need_in > t:
            ok = False
        if ok and after and end + need_out + buf > after[0][0]:
            ok = False
        if ok and not before and place and t - need_in < day_window(day, keys)[0] - timedelta(hours=1):
            ok = False  # don't make him leave home before his day starts
        if ok:
            return t
        t += timedelta(minutes=step)
    return None


def plan_trip(start, place, events, keys=None, travel=None):
    """For something at `place` starting `start`: (minutes, from_place_name_or_address, leave_by, clash).
    clash = the event he'd have to leave early, or "". minutes 0 = no trip worth a block."""
    if not place:
        return 0, "", start, ""
    travel = travel or (lambda a, b: travel_minutes(a, b, keys))
    home = places(keys)["home"]
    start = _naive(start)
    prev = None
    for e in sorted((_norm(e) for e in events), key=lambda e: _naive(e["start"])):
        if e.get("all_day"):
            continue
        if _naive(e["end"]) <= start and _naive(e["end"]).date() == start.date():
            prev = e
    origin = place_of(prev.get("title", ""), prev.get("where", ""), keys) if prev else ""
    origin = origin or home
    minutes = travel(origin, place)
    if minutes < NEAR_MINUTES:
        return 0, origin, start, ""
    leave = start - timedelta(minutes=minutes)
    clash = prev["title"] if prev and _naive(prev["end"]) > leave else ""
    return minutes, _name_of(origin, keys), leave, clash


def _name_of(address, keys=None):
    for name, addr in places(keys).items():
        if addr == address:
            return name
    return address


def travel_blocks_on(keys=None):
    return _setting(keys, "TRAVEL_BLOCKS", "1") not in ("0", "false", "no", "off")


def prayers_on(keys=None):
    return _setting(keys, "SCHEDULE_PRAYERS", "1") not in ("0", "false", "no", "off")
