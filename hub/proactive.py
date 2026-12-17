"""Hikari speaking up before he's asked (ziad, Dec 8: "much smarter and more proactive").

- Nudger: how a nudge reaches him. Speaker when he's home (held by the desk sensor while he's out of the
  room), Telegram when his phone says he's out. Each nudge key is said once (per day by default), at most
  HUB_NUDGES_PER_HOUR spoken an hour, nothing in quiet hours (HUB_NUDGE_QUIET, "23-8") unless urgent, and
  "stop nudging me" / "be quiet for an hour" mutes it.
- WhyLog: why.jsonl, one line per thing done or said on its own and the reason. "Why did you do that?" /
  "why did the light turn off?" answers from it. A Telegram digest of the day at HUB_DIGEST (21:30).
- Planner (calendar, every minute, events cached 10 min):
  - evening preview at HUB_EVENING (21:00): tomorrow's first events, weather, Canvas work due, a bedtime;
  - leave-now: an event with a real place gets "time to leave" at start - drive time (OSM, free) - 10 min,
    a bit earlier in rain or snow; other timed events get a heads-up HUB_EVENT_HEADSUP (10) min before;
  - study: at HUB_STUDY_HOUR (16) Canvas work due in the next two days, once a day each.

Free services only (Open-Meteo, OpenStreetMap Nominatim + OSRM), no model. Python 3.8, stdlib + requests."""
import json
import os
import re
import threading
import time
from datetime import datetime, timedelta

import requests
from quiet import quiet  # noqa: E402

UA = {"User-Agent": "Hikari-home-assistant/1.0"}
ONLINE_PLACE = re.compile(r"https?://|\b(zoom|teams|meet\.google|online|virtual|webex|discord|call)\b", re.I)
DEADLINE = re.compile(r"\b(due|assignment|quiz|exam|midterm|final|test|lab|homework|essay|project|report|"
                      r"submission|deadline)\b", re.I)


def _hours(text, default):
    a, _, b = (text or default).partition("-")
    try:
        return int(a), int(b)
    except ValueError:
        a, _, b = default.partition("-")
        return int(a), int(b)


def _hhmm(text, default):
    try:
        h, _, m = (text or default).partition(":")
        return int(h), int(m or 0)
    except ValueError:
        return _hhmm(default, default)


def in_hours(hour, span):
    """span (a, b) wraps past midnight when a > b ("23-8")."""
    a, b = span
    return a <= hour < b if a <= b else hour >= a or hour < b


def clock(dt):
    return dt.strftime("%I:%M %p").lstrip("0").replace(":00 ", " ")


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
    except OSError as e:
        quiet("proactive", e)


# ---------- why did you do that ----------

WHY_ASK = re.compile(r"\bwhy (?:did|do|are|were|was|is|does|have) (?:you|the|it|that|my|this)\b|\bwhy'?d you\b|"
                     r"\bwhat was that (?:for|about)\b|\bwhy (?:the|that) (?:message|reminder|ping|nudge)\b")
TOPICS = ("light", "music", "remind", "leave", "study", "water", "stand", "sleep", "email", "package", "bill")


class WhyLog:
    def __init__(self, folder):
        self.path = os.path.join(folder, "why.jsonl")
        self.lock = threading.Lock()

    def add(self, did, why, now=None):
        line = {"t": time.time() if now is None else now, "did": did, "why": why}
        with self.lock:
            try:
                with open(self.path, "a") as f:
                    f.write(json.dumps(line) + "\n")
            except OSError as e:
                quiet("proactive", e)

    def since(self, t):
        out = []
        try:
            with open(self.path) as f:
                for line in f:
                    try:
                        e = json.loads(line)
                    except ValueError:
                        continue
                    if e.get("t", 0) >= t:
                        out.append(e)
        except OSError:
            pass
        return out

    def answer(self, text, now=None):
        """His "why did you ...?": the reason for the newest matching thing (None if he didn't ask why)."""
        if not WHY_ASK.search(text):
            return None
        now = time.time() if now is None else now
        recent = self.since(now - 12 * 3600)
        if not recent:
            return "I haven't done anything on my own in the last few hours, sir."
        want = [w for w in TOPICS if w in text]
        pick = next((e for e in reversed(recent) if any(w in (e["did"] + " " + e["why"]).lower() for w in want)),
                    None) if want else None
        e = pick or recent[-1]
        ago = int((now - e["t"]) / 60)
        when = "just now" if ago < 2 else "{} minutes ago".format(ago) if ago < 90 else \
            "at " + clock(datetime.fromtimestamp(e["t"]))
        return "{} {}, because {}.".format(e["did"][0].upper() + e["did"][1:], when, e["why"].rstrip("."))

    def digest(self, now=None):
        """Today's things done on its own, for the evening Telegram (None if nothing)."""
        now = datetime.now() if now is None else now
        today = self.since(now.replace(hour=0, minute=0, second=0, microsecond=0).timestamp())
        if not today:
            return None
        lines = ["- {} {} ({})".format(clock(datetime.fromtimestamp(e["t"])), e["did"], e["why"]) for e in today[-15:]]
        return "What I did on my own today ({}):\n{}".format(len(today), "\n".join(lines))


# ---------- how a nudge reaches him ----------

MUTE = re.compile(r"\b(?:stop|no more|quit|enough) (?:the )?(?:nudg\w*|remind\w*|bugging|interrupt\w*|checking in)\b|"
                  r"\bbe quiet for (?:an?|the|one|\d+) (?:hour|while|bit|minute|night)s?\b|"
                  r"\b(?:do not|don'?t) disturb\b")
UNMUTE = re.compile(r"\b(?:nudges?|reminders?|nudging) (?:back )?on\b|\byou can (?:nudge|remind|bug) me again\b")


class Nudger:
    """deliver(text): speaker / held / Telegram, as for reminders (Hub._remind).
    ping(text): Telegram only. out(): True when his phone says he's out."""
    def __init__(self, folder, deliver, ping, why, out=lambda: False, clock=time.time):
        self.path = os.path.join(folder, "nudges.json")
        self.deliver, self.ping, self.why, self.out, self.clock = deliver, ping, why, out, clock
        self.state = _read(self.path, {})
        self.quiet = _hours(os.getenv("HUB_NUDGE_QUIET"), "23-8")
        self.per_hour = int(os.getenv("HUB_NUDGES_PER_HOUR", "3") or 3)
        self.spoken = []

    def sent(self, key):
        return self.state.get("sent", {}).get(key)

    def muted(self, now=None):
        return (self.clock() if now is None else now) < self.state.get("muted_until", 0)

    def mute(self, text, now=None):
        """His "stop nudging me" / "be quiet for an hour" / "nudges back on": the reply, or None."""
        now = self.clock() if now is None else now
        if UNMUTE.search(text):
            self.state["muted_until"] = 0
            _write(self.path, self.state)
            return "Okay, I'll speak up again when something comes up."
        if not MUTE.search(text):
            return None
        m = re.search(r"(\d+|an?|one) (hour|minute)", text)
        if m:
            n = 1 if not m.group(1).isdigit() else int(m.group(1))
            secs = n * (3600 if m.group(2) == "hour" else 60)
        else:  # until tomorrow morning
            d = datetime.fromtimestamp(now) + timedelta(days=1)
            secs = d.replace(hour=self.quiet[1], minute=0, second=0).timestamp() - now
        self.state["muted_until"] = now + secs
        _write(self.path, self.state)
        until = clock(datetime.fromtimestamp(now + secs))
        return "Okay, sir. No nudges until {}. Reminders you set still come.".format(until)

    def send(self, key, text, why, every=20 * 3600, urgent=False, here_only=False, now=None):
        """Say one nudge if it's due. True if it went out.
        here_only: skip it (don't Telegram it) when he's out (stand up, water...)."""
        now = self.clock() if now is None else now
        last = self.sent(key)
        if last and now - last < every:
            return False
        if not urgent and (self.muted(now) or in_hours(datetime.fromtimestamp(now).hour, self.quiet)):
            return False
        out = self.out()
        if out and here_only:
            return False
        self.spoken = [t for t in self.spoken if now - t < 3600]
        try:
            if out or (len(self.spoken) >= self.per_hour and not urgent):
                self.ping(text)
            else:
                self.spoken.append(now)
                self.deliver(text)
        except Exception as e:
            quiet("proactive", e)
            return False
        self.state.setdefault("sent", {})[key] = now
        self.state["sent"] = {k: v for k, v in self.state["sent"].items() if now - v < 8 * 86400}
        _write(self.path, self.state)
        self.why.add("told you: " + text[:90], why, now)
        return True


# ---------- free travel time ----------

def travel_minutes(place, home, cache, get=requests.get):
    """Driving minutes from home (lat, lon) to `place` (OSM Nominatim + OSRM, both free), or None.
    cache: dict kept by the caller (place -> minutes or None), so each place is looked up once."""
    if place in cache:
        return cache[place]
    mins = None
    try:
        r = get("https://nominatim.openstreetmap.org/search", headers=UA, timeout=8,
                params={"q": place, "format": "json", "limit": 1,
                        "viewbox": "{},{},{},{}".format(home[1] - 1.5, home[0] + 1, home[1] + 1.5, home[0] - 1)})
        hits = r.json()
        if hits:
            lat, lon = float(hits[0]["lat"]), float(hits[0]["lon"])
            r = get("https://router.project-osrm.org/route/v1/driving/{},{};{},{}".format(home[1], home[0], lon, lat),
                    headers=UA, timeout=8, params={"overview": "false"})
            secs = r.json()["routes"][0]["duration"]
            mins = int(round(secs * 1.2 / 60.0))  # OSRM has no traffic: +20%
    except Exception as e:
        quiet("proactive", e)
        return None  # don't cache a network failure
    cache[place] = mins
    return mins


def weather_now(home, get=requests.get):
    """{"code", "temp", "tomorrow": {...}} from Open-Meteo, or None."""
    try:
        r = get("https://api.open-meteo.com/v1/forecast", timeout=6, params={
            "latitude": home[0], "longitude": home[1], "timezone": "auto",
            "current": "temperature_2m,weather_code",
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max,weather_code,snowfall_sum",
            "forecast_days": 2})
        j = r.json()
        d = j["daily"]
        return {"code": j["current"]["weather_code"], "temp": j["current"]["temperature_2m"],
                "tomorrow": {"hi": d["temperature_2m_max"][1], "lo": d["temperature_2m_min"][1],
                             "rain": d["precipitation_probability_max"][1], "code": d["weather_code"][1],
                             "snow": d["snowfall_sum"][1]}}
    except Exception as e:
        quiet("proactive", e)
        return None


def wet(code):
    """WMO code -> "snow" / "rain" / None."""
    if code is None:
        return None
    if 71 <= code <= 77 or code in (85, 86):
        return "snow"
    if 51 <= code <= 67 or 80 <= code <= 82 or code >= 95:
        return "rain"
    return None


def tomorrow_weather(t):
    if not t:
        return ""
    bits = "Tomorrow {:.0f} to {:.0f} degrees".format(t["lo"], t["hi"])
    if (t.get("snow") or 0) >= 1:
        bits += ", about {:.0f} centimetres of snow".format(t["snow"])
    elif (t.get("rain") or 0) >= 50:
        bits += ", {}% chance of rain, so take an umbrella".format(int(t["rain"]))
    if t["lo"] <= -10:
        bits += ". Bundle up"
    return bits + "."


# ---------- the planner ----------

class Planner:
    """events(keys, now, days) -> week_events() list; keys() -> dict; home = (lat, lon)."""
    def __init__(self, folder, keys, events, nudger, home, weather=weather_now, travel=travel_minutes,
                 now=datetime.now):
        self.keys, self.get_events, self.nudger, self.home = keys, events, nudger, home
        self.weather, self.travel, self.now = weather, travel, now
        self.cache_path = os.path.join(folder, "travel_cache.json")
        self.places = _read(self.cache_path, {})
        self.evening = _hhmm(os.getenv("HUB_EVENING"), "21:00")
        self.digest_at = _hhmm(os.getenv("HUB_DIGEST"), "21:30")
        self.study_hour = int(os.getenv("HUB_STUDY_HOUR", "16") or 16)
        self.headsup = int(os.getenv("HUB_EVENT_HEADSUP", "10") or 0)
        self.buffer = int(os.getenv("HUB_LEAVE_BUFFER", "10") or 10)
        self._events, self._got = None, 0.0
        self.extra = []  # more jobs: fn(now, nudger) (mail_watch.MailWatch.tick, ...)

    def events(self, now):
        if self._events is None or time.time() - self._got > 600:
            try:
                self._events = self.get_events(self.keys(), now, 3) or []
            except Exception as e:
                quiet("proactive", e)
                self._events = self._events or []
            self._got = time.time()
        return self._events

    def tick(self, now=None):
        now = now or self.now()
        events = self.events(now)
        for job in (self.upcoming, self.evening_preview, self.study, self.digest):
            try:
                job(now, events)
            except Exception as e:
                quiet("proactive", e)
        for job in self.extra:
            try:
                job(now, self.nudger)
            except Exception as e:
                quiet("proactive", e)

    def _due(self, now, hm):
        return (now.hour, now.minute) >= hm and now.hour < hm[0] + 2

    def upcoming(self, now, events):
        for e in events:
            if e["all_day"] or e["start"] <= now or e["start"] - now > timedelta(hours=3):
                continue
            key = "event:{}:{:%Y%m%d%H%M}".format(e["title"][:40], e["start"])
            place = (e.get("where") or "").strip()
            left = (e["start"] - now).total_seconds() / 60.0
            if place and not ONLINE_PLACE.search(place):
                had = place in self.places
                drive = self.travel(place, self.home, self.places)
                if not had and place in self.places:  # a cache hit changed nothing: no rewrite every minute
                    _write(self.cache_path, self.places)
                if drive is not None:
                    w = self.weather(self.home) if left <= drive + self.buffer + 25 else None
                    extra = {"snow": 10, "rain": 5}.get(wet(w and w["code"]), 0)
                    leave = drive + self.buffer + extra
                    if left <= leave:
                        note = {"snow": " It's snowing, so I gave you ten extra minutes.",
                                "rain": " It's raining, take an umbrella."}.get(wet(w and w["code"]), "")
                        self.nudger.send(key, "Time to leave for {} at {}, sir. It's about {} minutes' drive.{}".format(
                            e["title"], clock(e["start"]), drive, note),
                            "{} starts at {} and it's about {} minutes away".format(e["title"], clock(e["start"]), drive),
                            urgent=True)
                    continue
            if self.headsup and left <= self.headsup:
                self.nudger.send(key, "{} starts in {} minutes, sir.".format(e["title"], max(1, int(round(left)))),
                                 "it's on your calendar at " + clock(e["start"]))

    def evening_preview(self, now, events):
        if not self._due(now, self.evening):
            return
        day = (now + timedelta(days=1)).date()
        tomorrow = [e for e in events if e["start"].date() == day]
        timed = [e for e in tomorrow if not e["all_day"]]
        bits = []
        if timed:
            first = timed[0]
            bits.append("Tomorrow you've got {} thing{}, starting with {} at {}.".format(
                len(tomorrow), "" if len(tomorrow) == 1 else "s", first["title"], clock(first["start"])))
            rest = [e["title"] for e in timed[1:3]]
            if rest:
                bits.append("Then " + " and ".join(rest) + ".")
            wake = first["start"] - timedelta(hours=1)
            if wake.hour < 11:
                bed = wake - timedelta(hours=8)
                bits.append("For eight hours of sleep, be in bed by {}.".format(clock(bed)))
        elif tomorrow:
            bits.append("Tomorrow: " + ", ".join(e["title"] for e in tomorrow[:3]) + ".")
        else:
            bits.append("Nothing on your calendar tomorrow.")
        due = [e for e in tomorrow if e.get("canvas") or DEADLINE.search(e["title"])]
        if due:
            bits.append("Due tomorrow: " + ", ".join(e["title"] for e in due[:3]) + ".")
        w = self.weather(self.home)
        if w:
            bits.append(tomorrow_weather(w["tomorrow"]))
        self.nudger.send("evening:" + str(day), " ".join(bits), "it's your evening look at tomorrow")

    def study(self, now, events):
        if now.hour != self.study_hour:
            return
        soon = [e for e in events if (e.get("canvas") or DEADLINE.search(e["title"]))
                and now < e["start"] <= now + timedelta(days=2)]
        for e in soon[:2]:
            when = "tomorrow" if e["start"].date() == (now + timedelta(days=1)).date() else \
                "today" if e["start"].date() == now.date() else e["start"].strftime("%A")
            at = "" if e["all_day"] or (e["start"].hour, e["start"].minute) == (23, 59) else " at " + clock(e["start"])
            self.nudger.send("study:{}:{}".format(e["title"][:40], now.date()),
                             "Heads up, {} is due {}{}. Want to start on it now? Say focus mode and I'll set you up."
                             .format(e["title"], when, at),
                             "{} is due {} on your Canvas calendar".format(e["title"], when))

    def digest(self, now, events):
        if not self._due(now, self.digest_at) or self.nudger.sent("digest:" + str(now.date())):
            return
        text = self.nudger.why.digest(now)
        if text:
            try:
                self.nudger.ping(text)
            except Exception as e:
                quiet("proactive", e)
        self.nudger.state.setdefault("sent", {})["digest:" + str(now.date())] = time.time()
        _write(self.nudger.path, self.nudger.state)

    def loop(self, sleep=time.sleep):
        while True:
            self.tick()
            sleep(60)


# ---------- health nudges (desk sensor) ----------

class Health:
    """Stand up after HUB_STAND_MIN (50) sitting, water every HUB_WATER_MIN (120) while he's in the room
    (10 AM-9 PM), and once a night "it's late" when he's still at the desk at HUB_LATE_HOUR (1 AM).
    Needs the desk sensor: desk.zone() "desk"/"room"/"away"/None, desk.session = when he sat down.
    0 turns one off."""
    def __init__(self, desk):
        self.desk = desk
        self.stand = int(os.getenv("HUB_STAND_MIN", "50") or 0)
        self.water = int(os.getenv("HUB_WATER_MIN", "120") or 0)
        self.late = int(os.getenv("HUB_LATE_HOUR", "1") or 0)
        self.in_room_since = None

    def tick(self, now, nudger):
        stamp = now.timestamp()
        zone = self.desk.zone(stamp)
        if zone in ("desk", "room"):
            self.in_room_since = self.in_room_since or stamp
        else:
            self.in_room_since = None
        if zone is None:
            return
        sat = getattr(self.desk, "session", None)
        if zone == "desk" and sat and self.stand:
            mins = (stamp - sat) / 60.0
            n = int(mins // self.stand)
            if n >= 1:
                nudger.send("stand:{}:{}".format(int(sat), n),
                            "You've been sitting for {} minutes, sir. Stand up and stretch for a minute.".format(
                                int(mins)), "the desk sensor saw you sitting {} minutes straight".format(int(mins)),
                            here_only=True)
        if self.water and self.in_room_since and 10 <= now.hour < 21:
            slot = int((stamp - self.in_room_since) // (self.water * 60))
            if slot >= 1:
                nudger.send("water:{}:{}".format(now.date(), now.hour * 60 // self.water),
                            "Quick one, sir: have some water.",
                            "you've been in your room a couple of hours", every=self.water * 60 - 60, here_only=True)
        if self.late and zone == "desk" and now.hour == self.late:
            nudger.send("late:" + str(now.date()),
                        "It's past {}, sir. Wrap it up soon? You'll thank yourself tomorrow.".format(
                            clock(now.replace(minute=0)).replace(" AM", "")),
                        "you were still at your desk after {} AM".format(self.late), urgent=True)
