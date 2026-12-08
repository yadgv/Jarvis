"""Desk presence for the room hub: an LD2410C mmWave sensor on ziad's desk.

Two zones from one sensor (Dec 5): the ROOM (HUB_PRESENCE_ROOM_CM, 300) runs 1, 4, 5 and a short welcome
when he walks in (after 10+ min out, HUB_WELCOME_MIN; not at night unless HUB_WELCOME_AT_NIGHT=1);
the DESK (HUB_PRESENCE_DESK_CM, 40) runs 2, 3, desk questions and a debrief ("update me") when he sits
down after HUB_DEBRIEF_MIN (30) away. Each zone has a margin (desk +20 cm, room +50 cm) so the edge doesn't flicker.
What it does (all off by itself when there is no sensor: then the hub behaves exactly as before):
  1. Govee light off after HUB_LIGHTS_AWAY_MIN (10) minutes out of the room (any time); on again only after sunset / before sunrise (home coords); back on when he returns, but only if
     *we* turned it off, and not between HUB_PRESENCE_QUIET hours (0-7, midnight to 7 AM). Any light command or routine
     by him pauses this for 30 min (4 h after sleep / movie / mood / party).
  2. OLED dims after HUB_SCREEN_DIM_MIN (2) and turns off after HUB_SCREEN_OFF_MIN (10) minutes away
     (HDMI monitor too, with HUB_PRESENCE_MONITOR=1).
  3. Desk time: one line per stretch at the desk in ~/.jarvis-hub/desk.jsonl, shown on the Stats page.
  4. "Remind me in..." reminders that come due while he's away wait until he's back (and go to Telegram).
  5. The wake-word model skips quiet audio while the room has been empty HUB_EMPTY_MIN (5) minutes.
     Any loud sound runs it again at once, so a wake word is never missed; no sensor = always on.

Wiring (HUB_PRESENCE in ~/.jarvis-hub/keys.env, default "auto"):
  auto            look for the sensor's frames on /dev/ttyUSB* and /dev/ttyTHS1 (Nano UART, pins 8/10)
  /dev/ttyUSB0    a USB serial adapter (or /dev/ttyTHS1 for the UART pins); 256000 baud
  gpio:<n>        only the OUT pin, on sysfs GPIO <n> (e.g. pin 7 = gpio216); present/absent only
  off             no sensor
The LD2410C measures in 75 cm steps by default, so the desk zone is rough: watch the distance on the phone card and tune.
Python 3.8, stdlib + pyserial (only for the serial wiring).
"""
import glob
import math
import json
import os
import re
import subprocess
import threading
import time
from collections import deque
from datetime import datetime, timedelta

HEADER, FOOTER = b"\xf4\xf3\xf2\xf1", b"\xf8\xf7\xf6\xf5"
BAUD = 256000
STALE = 10.0       # no reading for this long: the sensor is gone (unknown, behave as before)
LEAVE = 90.0       # no target for this long: he's away (the sensor drops a still person now and then)
HOLD = 30 * 60     # a light command by him pauses the auto light this long
NIGHT_HOLD = 4 * 3600
NIGHT_ROUTINES = ("sleep", "movie", "mood", "party", "leaving")
RESTORE_WITHIN = 12 * 3600  # don't turn on a light we turned off longer ago than this
NIGHT_HOUR = 4      # away from the desk across 4 AM (or "good night" said) = he slept, not "away"
SLEPT_WITHIN = 16 * 3600  # a "good night" counts this long


def _env_min(name, default):
    try:
        return float(os.getenv(name, default)) * 60
    except ValueError:
        return float(default) * 60


def sun_times(day, lat, lon):
    """(sunrise, sunset) as unix times for that date at lat/lon (east +), from the sunrise equation
    (about a minute off). None in polar day/night."""
    n = (datetime(day.year, day.month, day.day) - datetime(2000, 1, 1)).days  # days since J2000 noon
    jstar = n - lon / 360.0
    m = math.radians((357.5291 + 0.98560028 * jstar) % 360)
    c = 1.9148 * math.sin(m) + 0.02 * math.sin(2 * m) + 0.0003 * math.sin(3 * m)
    lam = math.radians((math.degrees(m) + c + 180 + 102.9372) % 360)
    transit = 2451545.0 + jstar + 0.0053 * math.sin(m) - 0.0069 * math.sin(2 * lam)  # Julian date
    dec = math.asin(math.sin(lam) * math.sin(math.radians(23.44)))
    phi = math.radians(lat)
    cos_w = (math.sin(math.radians(-0.833)) - math.sin(phi) * math.sin(dec)) / (math.cos(phi) * math.cos(dec))
    if not -1 <= cos_w <= 1:
        return None
    w = math.degrees(math.acos(cos_w)) / 360.0
    return (transit - w - 2440587.5) * 86400, (transit + w - 2440587.5) * 86400


def sun_down(now, lat, lon):
    """Is it dark (before sunrise or after sunset) at lat/lon? True if it can't be worked out."""
    times = sun_times(datetime.fromtimestamp(now).date(), lat, lon)
    if not times:
        return True
    return not times[0] <= now < times[1]


# ---------- the LD2410C serial protocol ----------

def parse(buf):
    """(readings, rest of the buffer). A reading: {"state": 0 none / 1 moving / 2 still / 3 both,
    "move_cm", "move_energy", "still_cm", "still_energy", "dist_cm"}. Basic and engineering frames."""
    out = []
    while True:
        i = buf.find(HEADER)
        if i < 0:
            return out, buf[-3:]
        buf = buf[i:]
        if len(buf) < 6:
            return out, buf
        n = buf[4] | buf[5] << 8
        if n > 64:  # not a real frame: skip this header
            buf = buf[4:]
            continue
        if len(buf) < 6 + n + 4:
            return out, buf
        data, end = buf[6:6 + n], buf[6 + n:10 + n]
        buf = buf[10 + n:] if end == FOOTER else buf[4:]
        if end != FOOTER or n < 11 or data[0] not in (1, 2) or data[1] != 0xAA:
            continue
        out.append({"state": data[2] & 3, "move_cm": data[3] | data[4] << 8, "move_energy": data[5],
                    "still_cm": data[6] | data[7] << 8, "still_energy": data[8], "dist_cm": data[9] | data[10] << 8})


def someone(reading, max_cm=None):
    """Is this reading a person (within max_cm)?"""
    s = reading.get("state", 0)
    if not s:
        return False
    if not max_cm:
        return True
    near = [d for bit, d in ((1, reading.get("move_cm")), (2, reading.get("still_cm"))) if s & bit and d]
    return not near or min(near) <= max_cm


class SerialSource:
    """The sensor's UART (USB adapter or the Nano's pins)."""
    def __init__(self, port):
        import serial  # pyserial
        self.port = port
        self.ser = serial.Serial(port, BAUD, timeout=0.2)
        self.buf = b""

    def read(self):
        """Readings that arrived since the last call ([] if none)."""
        self.buf += self.ser.read(256)
        got, self.buf = parse(self.buf)
        return got

    def close(self):
        try:
            self.ser.close()
        except Exception:
            pass


class GpioSource:
    """Only the OUT pin (high = someone there), through sysfs."""
    def __init__(self, number):
        self.path = "/sys/class/gpio/gpio{}/value".format(number)
        if not os.path.exists(self.path):
            with open("/sys/class/gpio/export", "w") as f:  # needs the gpio group (JetPack's udev rule)
                f.write(str(number))
            time.sleep(0.2)
        self.port = "gpio{}".format(number)

    def read(self):
        time.sleep(0.2)
        with open(self.path) as f:
            return [{"state": 1 if f.read().strip() == "1" else 0}]

    def close(self):
        pass


def open_source(setting, log=print):
    """The sensor named by HUB_PRESENCE, or None. auto: the first port that sends LD2410C frames."""
    setting = (setting or "auto").strip()
    if setting.lower() in ("off", "0", "no", "none"):
        return None
    if setting.startswith("gpio:"):
        return GpioSource(int(setting[5:]))
    ports = [setting] if setting.lower() != "auto" else sorted(glob.glob("/dev/ttyUSB*")) + ["/dev/ttyTHS1"]
    for port in ports:
        if not os.path.exists(port):
            continue
        try:
            src = SerialSource(port)
        except ImportError:
            log("presence sensor: pyserial isn't installed (re-run install_nano.sh)")
            return None
        except Exception as e:
            if setting.lower() != "auto":
                log("presence sensor: can't open {} ({})".format(port, e))
            continue
        end = time.time() + 2.0
        while time.time() < end:
            try:
                if src.read():
                    return src
            except Exception:
                break
        src.close()
        if setting.lower() != "auto":
            log("presence sensor: no LD2410C frames on {} (check TX/RX and 5V)".format(port))
    return None


# ---------- present / away ----------

class Presence:
    """present(now): True, False, or None when there's no working sensor (then nothing changes)."""
    def __init__(self, leave=LEAVE, stale=STALE):
        self.leave, self.stale = leave, stale
        self.last_reading = self.last_seen = self.since = self.last_seen_before = None
        self.reading = {}  # the newest raw reading (distance, energy), for the phone app
        self.lock = threading.Lock()

    def feed(self, there, now=None, reading=None):
        now = time.time() if now is None else now
        with self.lock:
            if self.last_reading is None or now - self.last_reading > self.stale:
                self.since = now  # (re)started: "away" counts from here, not from before the gap
            self.last_reading = now
            self.reading = reading or {}
            if there:
                if self.last_seen is None or now - self.last_seen >= self.leave:
                    self.last_seen_before = self.last_seen or self.since  # end of the time away
                self.last_seen = now

    def present(self, now=None):
        now = time.time() if now is None else now
        if self.last_reading is None or now - self.last_reading > self.stale:
            return None
        return self.last_seen is not None and now - self.last_seen < self.leave

    def away_for(self, now=None):
        """Seconds since he was last seen; 0 if he's here; None if unknown."""
        now = time.time() if now is None else now
        p = self.present(now)
        if p is None:
            return None
        if p:
            return 0.0
        return now - max(self.last_seen or 0, self.since or now)


# ---------- desk time ----------

def load_sessions(path, days=30, now=None):
    since = (now or time.time()) - days * 86400
    out = []
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    s = json.loads(line)
                except ValueError:
                    continue
                if isinstance(s, dict) and s.get("end", 0) >= since:
                    out.append(s)
    except OSError:
        pass
    return out


def _per_day(spans, first, n):
    """Minutes per day for n days starting at date `first` (spans split at midnight)."""
    per_day = {(first + timedelta(days=d)).isoformat(): 0.0 for d in range(n)}
    for a, b in spans:
        while a < b:
            day = datetime.fromtimestamp(a).date()
            cut = min(b, datetime.combine(day + timedelta(days=1), datetime.min.time()).timestamp())
            if day.isoformat() in per_day:
                per_day[day.isoformat()] += (cut - a) / 60.0
            a = cut
    return [[k, int(round(v))] for k, v in sorted(per_day.items())]


def _hhmm(t):
    return datetime.fromtimestamp(t).strftime("%H:%M")


def desk_summary(sessions, now=None, days=7, current=None):
    """Desk time for the Stats page: minutes per day (split at midnight), today, the stretch going on now,
    plus (Dec 8) today's timeline, stretches, breaks, hour-of-day pattern and the previous period."""
    now = now or time.time()
    spans = sorted([(s["start"], s["end"]) for s in sessions] + ([(current, now)] if current else []))
    today = datetime.fromtimestamp(now).date()
    first = today - timedelta(days=days - 1)
    rows = _per_day(spans, first, days)
    prev = _per_day(spans, first - timedelta(days=days), days)
    start_ts = datetime.combine(first, datetime.min.time()).timestamp()
    midnight = datetime.combine(today, datetime.min.time()).timestamp()
    in_range = [(max(a, start_ts), b) for a, b in spans if b > start_ts]
    lengths = [(b - a) / 60.0 for a, b in in_range]
    # today's stretches as [start minute of day, end minute of day] for the timeline bar
    tl = [(max(a, midnight), b) for a, b in spans if b > midnight]
    breaks = [(tl[i + 1][0] - tl[i][1]) / 60.0 for i in range(len(tl) - 1)]
    # average desk minutes in each hour of the day, over the days in range
    hours = [0.0] * 24
    for a, b in in_range:
        while a < b:
            cut = min(b, (int(a // 3600) + 1) * 3600)
            hours[datetime.fromtimestamp(a).hour] += (cut - a) / 60.0
            a = cut
    total = sum(r[1] for r in rows)
    best = max(rows, key=lambda r: r[1]) if rows and total else None
    return {"days": rows, "today_min": rows[-1][1] if rows else 0,
            "avg_min": int(round(total / len(rows))) if rows else 0,
            "now_min": int((now - current) / 60) if current else None,
            "total_min": total, "prev_total_min": sum(r[1] for r in prev),
            "best_day": best,
            "stretches": len(lengths), "longest_min": int(round(max(lengths))) if lengths else 0,
            "avg_stretch_min": int(round(sum(lengths) / len(lengths))) if lengths else 0,
            "long_sits": sum(1 for x in lengths if x >= 60),   # an hour or more without getting up
            "hours": [round(h / max(1, days), 1) for h in hours],
            "today": {"timeline": [[int((a - midnight) / 60), int((b - midnight) / 60)] for a, b in tl],
                      "first": _hhmm(tl[0][0]) if tl else None, "last": _hhmm(tl[-1][1]) if tl else None,
                      "stretches": len(tl), "breaks": len(breaks),
                      "longest_min": int(round(max((b - a) / 60.0 for a, b in tl))) if tl else 0,
                      "longest_break_min": int(round(max(breaks))) if breaks else 0}}


# ---------- what the hub does with it ----------

DESK_ASK = re.compile(
    r"\b(how long|how much time|since when|how many (?:hours|minutes))\b.*\b(desk|sitting|sat|been here|been "
    r"working|at my (?:pc|computer))\b"
    r"|\bdesk time\b|\btime at (?:the|my) desk\b"
    r"|\b(?:am i|is (?:someone|anyone|anybody)) (?:at|by|near|in) (?:the|my) (?:desk|room)\b"
    r"|\bwhen did i (?:leave|get up|get back|sit down|come back)\b"
    r"|\bhow (?:long|far) (?:have i been away|am i from (?:the|my) desk)\b")


def _span(secs):
    secs = int(secs)
    h, m = divmod(secs // 60, 60)
    if h:
        return "{} hour{}{}".format(h, "s" if h != 1 else "", " and {} minute{}".format(m, "s" if m != 1 else "")
                                    if m else "")
    if m:
        return "{} minute{}".format(m, "s" if m != 1 else "")
    return "less than a minute"


def _clock(t):
    return datetime.fromtimestamp(t).strftime("%I:%M %p").lstrip("0")


def nearest_cm(reading):
    """How far the target is (cm), or None when the reading has no distance (OUT pin) or no target."""
    s = reading.get("state", 0)
    if not s:
        return None
    near = [d for bit, d in ((1, reading.get("move_cm")), (2, reading.get("still_cm"))) if s & bit and d]
    return min(near) if near else (reading.get("dist_cm") or None)


class Zone(Presence):
    """Presence within limit_cm, with a margin so he doesn't flicker in and out at the edge:
    he's in once a target is within limit_cm and stays in until it's past limit_cm + margin."""
    def __init__(self, limit_cm, margin_cm, leave=LEAVE, stale=STALE):
        Presence.__init__(self, leave, stale)
        self.limit, self.margin, self.inside = limit_cm, margin_cm, False

    def hit(self, reading):
        if not reading.get("state", 0):
            return False
        d = nearest_cm(reading)
        if d is None or not self.limit:  # OUT pin (no distance) or no limit: anyone counts
            return True
        return d <= self.limit + (self.margin if self.inside else 0)

    def feed_readings(self, readings, now=None):
        there = any(self.hit(r) for r in readings)
        self.inside = there or (self.inside and self.present(now) is True)
        self.feed(there, now, readings[-1] if readings else None)


class Desk:
    """Reads the sensor and acts on it, in two zones (ziad, Dec 5):
      room (HUB_PRESENCE_ROOM_CM, 300): Govee light on/off, a short welcome, held reminders, wake-word saver
      desk (HUB_PRESENCE_DESK_CM, 40): OLED awake/dim/off, desk time, desk questions, a debrief when he sits down
    Every hook is optional and every failure is logged, never raised.
    light(action) -> reply; speak(text); ping(text) (Telegram); screen(level) "on"/"dim"/"off";
    debrief() -> what's new to tell him, or "" / None.
    morning() -> a short good-morning briefing: said instead of the welcome back / debrief on his first
    return after sleeping (ziad, Dec 7: waking up isn't coming back from being away)."""
    def __init__(self, hub_dir, light=None, speak=None, ping=None, screen=None, log=print, presence=None,
                 debrief=None, home=None, morning=None):
        self.path = os.path.join(hub_dir, "desk.jsonl")
        self.light, self.speak, self.ping, self.screen, self.log = light, speak, ping, screen, log
        self.debrief, self.morning = debrief, morning
        self.home = home  # (lat, lon): the light only comes on by itself after sunset / before sunrise
        desk_cm = float(os.getenv("HUB_PRESENCE_DESK_CM", "40") or 0) or None
        room_cm = float(os.getenv("HUB_PRESENCE_ROOM_CM", "") or os.getenv("HUB_PRESENCE_MAX_CM", "") or 300) or None
        self.presence = presence or Zone(desk_cm, 20)   # the desk
        self.room = Zone(room_cm, 50)                   # the room
        self.lights_after = _env_min("HUB_LIGHTS_AWAY_MIN", 10)
        self.dim_after = _env_min("HUB_SCREEN_DIM_MIN", 2)
        self.off_after = _env_min("HUB_SCREEN_OFF_MIN", 10)
        self.empty_after = _env_min("HUB_EMPTY_MIN", 5)
        self.welcome_after = _env_min("HUB_WELCOME_MIN", 10)
        self.debrief_after = _env_min("HUB_DEBRIEF_MIN", 30)
        self.welcome_at_night = os.getenv("HUB_WELCOME_AT_NIGHT", "") == "1"
        self.monitor = os.getenv("HUB_PRESENCE_MONITOR", "") == "1"
        q = os.getenv("HUB_PRESENCE_QUIET", "0-7").split("-")
        self.quiet = (int(q[0]), int(q[1])) if len(q) == 2 and all(x.strip().isdigit() for x in q) else None
        self.was = self.room_was = None   # last present() answers (desk, room)
        self.session = None      # start of the stretch at the desk going on now
        self.room_since = None   # when he came into the room
        self.off_by_us = None    # when we turned the light off
        self.auto_done = False   # light already handled for this time away
        self.hold_until = 0.0
        self.held = []           # reminders waiting for him
        self.level = "on"
        self.source = None
        m = os.getenv("HUB_MORNING", "5-13").split("-")
        self.morning_hours = (int(m[0]), int(m[1])) if len(m) == 2 and all(x.strip().isdigit() for x in m) \
            else (5, 13)
        self.slept_at = None     # he said good night
        self.desk_left = None    # when he last got up from the desk
        self.greeted_at = None   # last good morning (by us or his "good morning" routine)

    def feed(self, readings, now=None):
        """Sensor readings (parse() dicts) for both zones."""
        self.presence.feed_readings(readings, now)
        self.room.feed_readings(readings, now)

    # --- things the hub tells us ---
    def manual_light(self, routine=None, now=None):
        """He changed the light himself (voice, phone, a routine): hands off for a while."""
        now = time.time() if now is None else now
        self.hold_until = now + (NIGHT_HOLD if routine in NIGHT_ROUTINES else HOLD)
        self.off_by_us = None

    def went_to_sleep(self, now=None):
        """His "good night" routine: the next return in the morning gets a good morning, not a welcome back."""
        self.slept_at = time.time() if now is None else now

    def said_good_morning(self, now=None):
        """He said good morning himself (or we did): no second one today."""
        self.greeted_at = time.time() if now is None else now
        self.slept_at = None

    def morning_due(self, now):
        """True on his first return of the morning after sleeping."""
        d = datetime.fromtimestamp(now)
        a, b = self.morning_hours
        if not self.morning or not a <= d.hour < b:
            return False
        if self.greeted_at and datetime.fromtimestamp(self.greeted_at).date() == d.date():
            return False
        if self.slept_at and now - self.slept_at < SLEPT_WITHIN:
            return True
        night = d.replace(hour=NIGHT_HOUR, minute=0, second=0, microsecond=0).timestamp()
        left = self.desk_left or self.presence.since  # (since: the hub restarted overnight)
        return left is not None and left < night <= now

    def _good_morning(self, now):
        self.said_good_morning(now)
        self.log("presence: first return after sleeping, good morning")
        say = [self._call(self.morning) or "Good morning, sir."] + self.held
        self.held = []
        self._call(self.speak, " ".join(say))

    def remind(self, text, now=None):
        """A reminder came due: say it now, or keep it until he's back in the room."""
        if self.room.present(now) is False:
            self.held.append(text)
            self.log("reminder held until he's back: " + text)
            self._call(self.ping, "Reminder (you're out of your room): " + text)
        else:
            self._call(self.speak, text)

    def room_empty(self, now=None):
        """True only when a working sensor says nobody's been in the room for HUB_EMPTY_MIN minutes."""
        away = self.room.away_for(now)
        return away is not None and away >= self.empty_after

    def zone(self, now=None):
        """"desk", "room", "away", or None (no sensor)."""
        d, r = self.presence.present(now), self.room.present(now)
        if d is None and r is None:
            return None
        return "desk" if d else "room" if r else "away"

    def status(self, now=None):
        now = time.time() if now is None else now
        z = self.zone(now)
        if z is None:
            return None
        if z == "desk":
            return "at desk {}m".format(int((now - (self.session or now)) / 60))
        if z == "room":
            return "in room {}m".format(int((now - (self.room_since or now)) / 60))
        return "away from room {}m".format(int((self.room.away_for(now) or 0) / 60))

    def live(self, now=None):
        """For the phone app's presence card: where he is, for how long, and how far. None = no sensor."""
        now = time.time() if now is None else now
        z = self.zone(now)
        if z is None:
            return None
        r = self.room.reading or self.presence.reading or {}
        s = r.get("state", 0)
        if z == "desk":
            for_s = now - (self.session or now)
        elif z == "room":
            for_s = now - (self.room_since or now)
        else:
            for_s = self.room.away_for(now) or 0
        return {"zone": z, "present": z == "desk", "in_room": z != "away", "for_s": int(for_s),
                "dist_cm": nearest_cm(r), "moving": bool(s & 1),
                "energy": max(r.get("move_energy", 0), r.get("still_energy", 0)),
                "desk_cm": self.presence.limit, "room_cm": self.room.limit,
                "today_min": self.summary(1, now)["today_min"] if os.path.exists(self.path) or self.session else 0}

    def answer(self, text, now=None):
        """A spoken desk question ("how long have I been sitting at my desk?"): the reply, or None."""
        t = (text or "").lower()
        if not DESK_ASK.search(t):
            return None
        now = time.time() if now is None else now
        p = self.presence.present(now)
        if p is None:
            return "I can't see the desk sensor right now, sir, so I don't know."
        if re.search(r"\broom\b", t):
            if self.room.present(now):
                return "Yes, sir, {} in the room.".format("you're" if re.search(r"am i", t) else "someone's")
            return "No one's in the room right now, sir. It's been empty for {}.".format(
                _span(self.room.away_for(now) or 0))
        today = (self.summary(1, now) or {}).get("today_min", 0)
        total = "about {} at the desk today".format(_span(today * 60)) if today else "no desk time logged today yet"
        if re.search(r"desk time|time at|how much time|how many|today", t) and not re.search(r"sitting|sat\b", t):
            return "You've had {}, sir.".format(total)
        if p:
            since = self.session or now
            if re.search(r"when did i", t):
                return "You sat down at {}, sir, {} ago.".format(_clock(since), _span(now - since))
            return "You've been at your desk for {}, sir. That's {}.".format(_span(now - since), total)
        away = self.presence.away_for(now) or 0
        left = now - away
        if re.search(r"am i|anyone|someone|anybody", t):
            return "No one's at the desk right now, sir. It's been empty for {}.".format(_span(away))
        return "You left the desk at {}, sir, {} ago. You've had {}.".format(_clock(left), _span(away), total)

    def summary(self, days=7, now=None):
        if self.presence.present(now) is None and not os.path.exists(self.path):
            return None  # no sensor, ever: the Stats page leaves the card out
        return desk_summary(load_sessions(self.path, 2 * days + 1, now), now, days, self.session)

    # --- the loop ---
    def _call(self, fn, *a):
        if fn:
            try:
                return fn(*a)
            except Exception as e:
                self.log("presence: {}: {}".format(type(e).__name__, e))
        return None

    def _quiet_hours(self, now):
        if not self.quiet:
            return False
        h, (a, b) = datetime.fromtimestamp(now).hour, self.quiet
        return a <= h or h < b if a > b else a <= h < b

    def _close_session(self, end):
        if self.session and end - self.session >= 60:
            try:
                with open(self.path, "a", encoding="utf-8") as f:
                    f.write(json.dumps({"start": round(self.session), "end": round(end)}) + "\n")
            except OSError as e:
                self.log("presence: couldn't save desk time ({})".format(e))
        self.session = None

    def _set_screen(self, level):
        if level == self.level:
            return
        self.level = level
        self._call(self.screen, level)
        if self.monitor and level in ("on", "off"):
            try:
                subprocess.run(["xset", "-display", ":0", "dpms", "force", level], timeout=5,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except Exception:
                pass

    def tick(self, now=None):
        now = time.time() if now is None else now
        self._room_tick(now)
        self._desk_tick(now)

    def _room_tick(self, now):
        """The room: light off when he's been out a while, back on + a short welcome when he comes in."""
        r = self.room.present(now)
        if r != self.room_was:
            if r:
                self._entered(now, came_back=self.room_was is False)
            else:
                self.room_since = None
            self.room_was = r
        if r is False:
            away = self.room.away_for(now) or 0
            if self.lights_after and away >= self.lights_after and not self.auto_done:
                self.auto_done = True
                if now >= self.hold_until:
                    self.log("presence: out of the room {} min, light off".format(int(away / 60)))
                    self._call(self.light, "off")
                    self.off_by_us = now

    def _entered(self, now, came_back):
        away = now - (self.room.last_seen_before or now) if came_back else 0
        self.room_since = now
        self.auto_done = False
        quiet = self._quiet_hours(now)
        dark = not self.home or sun_down(now, self.home[0], self.home[1])
        if self.off_by_us and now - self.off_by_us < RESTORE_WITHIN and now >= self.hold_until and not quiet \
                and dark:
            self.log("presence: back in the room, light on")
            self._call(self.light, "on")
        self.off_by_us = None
        if came_back and away >= self.welcome_after and self.morning_due(now):
            self._good_morning(now)
            return
        say = []
        if came_back and away >= self.welcome_after and (self.welcome_at_night or not quiet):
            say.append("Welcome back, sir.")
        if self.held and (self.welcome_at_night or not quiet):
            say = say or ["Welcome back, sir."]
            say += self.held
            self.held = []
        if say:
            self._call(self.speak, " ".join(say))

    def _desk_tick(self, now):
        """The desk: OLED awake while he's there, dim then off when he's not; desk time; a debrief on sitting down."""
        p = self.presence.present(now)
        if p != self.was:
            if p:
                away = now - (self.presence.last_seen_before or now) if self.was is False else 0
                self.session = now
                self._set_screen("on")
                if self.morning_due(now):
                    self._good_morning(now)
                elif self.greeted_at and self.greeted_at >= now - away:
                    pass  # said good morning since he left the desk: that was the debrief
                elif self.debrief and away >= self.debrief_after and not self._quiet_hours(now):
                    news = self._call(self.debrief)
                    if news:
                        self._call(self.speak, news)
            elif self.was:  # left, or the sensor stopped while he was here
                self.desk_left = self.presence.last_seen or now
                self._close_session(self.desk_left)
            if p is None:
                self._set_screen("on")  # no sensor: everything as before
            self.was = p
        if p is False:
            away = self.presence.away_for(now) or 0
            self._set_screen("off" if away >= self.off_after else "dim" if away >= self.dim_after else "on")

    def read_loop(self, setting=None):
        """Read the sensor forever; reconnect / look again every 5 minutes if it's missing."""
        setting = setting if setting is not None else os.getenv("HUB_PRESENCE", "auto")
        told = False
        while True:
            src = self.source = None
            try:
                src = open_source(setting, self.log)
            except Exception as e:
                self.log("presence sensor: {}".format(e))
            if src is None:
                if setting.strip().lower() in ("off", "0", "no", "none"):
                    return
                if not told:
                    self.log("no presence sensor found ({}); looking again every 5 min".format(setting))
                    told = True
                time.sleep(300)
                continue
            self.source, told = src, False
            self.log("presence sensor on {}".format(src.port))
            try:
                while True:
                    got = src.read()
                    if got:
                        self.feed(got)
            except Exception as e:
                self.log("presence sensor lost ({}: {}); looking again".format(type(e).__name__, e))
                src.close()
                time.sleep(5)

    def loop(self):
        while True:
            try:
                self.tick()
            except Exception as e:  # one bad tick (a failed welcome/debrief) must not stop the light and screen
                self.log("presence: tick failed ({}: {})".format(type(e).__name__, e))
            time.sleep(1.0)

    def start(self):
        threading.Thread(target=self.read_loop, daemon=True, name="presence-read").start()
        threading.Thread(target=self.loop, daemon=True, name="presence").start()


class WakeGate:
    """Skips the wake-word model on quiet audio while the room is empty (saves the Nano's CPU).
    Any loud chunk turns it back on for 2 s, after the last ~0.6 s it skipped, so nothing is missed."""
    def __init__(self, room_empty, keep=8):
        self.room_empty = room_empty
        self.skipped = deque(maxlen=keep)
        self.skipping = False
        self.hot_until = 0.0
        self.saved = 0

    def scores(self, predict, chunk, loud, now=None):
        now = time.time() if now is None else now
        if loud:
            self.hot_until = now + 2.0
        try:
            empty = now >= self.hot_until and self.room_empty(now)
        except Exception:
            empty = False
        if empty:
            self.skipped.append(chunk)
            self.skipping = True
            self.saved += 1
            return {}
        if self.skipping:
            self.skipping = False
            for c in self.skipped:
                predict(c)
            self.skipped.clear()
        return predict(chunk)
