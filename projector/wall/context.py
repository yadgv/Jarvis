"""What the wall scenes know about the world: time, music, sound level, weather,
next events, whether ziad is in the room.

Slow things (weather, calendar, the playing track) are refreshed on a
background thread, so a scene's draw never waits on the network. Every source
is optional: a missing library or no internet just leaves its field empty.
"""
import math
import random
import threading
import time
from datetime import datetime, timedelta

TRACK_EVERY = 3.0        # seconds between "what's playing" checks
WEATHER_EVERY = 15 * 60
EVENTS_EVERY = 5 * 60
PRESENCE_EVERY = 5.0
AWAY_AFTER = 120         # seconds nobody seen on the camera before the wall dims


class Context:
    def __init__(self, live=True):
        self.t = 0.0                    # seconds since the wall started
        self.track = {}                 # {"title", "artist", "album", "position", "length", "playing"}
        self.hint_track = {}            # what Hikari itself last started (when Windows can't say)
        self.weather = {}               # {"temp", "code", "text", "wind"}
        self.events = []                # [(datetime, title)]
        self.present = True
        self._level = 0.0
        self._loud = None               # loopback recorder, if the 'soundcard' library is there
        self._stop = threading.Event()
        self._last = {}
        if live:
            threading.Thread(target=self._loop, name="wall-context", daemon=True).start()

    # ---------- per frame ----------
    def tick(self, dt):
        self.t += dt

    def now(self):
        return datetime.now()

    def song(self):
        """(title, artist) of what's playing, or of what Hikari started, or ("", "")."""
        tr = self.track if self.track.get("title") else self.hint_track
        return tr.get("title", ""), tr.get("artist", "")

    def music_on(self):
        return bool(self.track.get("playing") or self.hint_track.get("title"))

    def level(self):
        """Sound level 0..1 for audio-reactive effects. Real loopback when available,
        else a soft 'beat' while music is on, else 0."""
        if self._loud is not None:
            return self._level
        if not self.music_on():
            return 0.0
        beat = (self.t * 1.6) % 1.0             # ~96 bpm pulse
        return 0.25 + 0.35 * math.exp(-beat * 5) + 0.1 * random.random()

    def stop(self):
        self._stop.set()

    # ---------- background ----------
    def _due(self, name, every):
        now = time.time()
        if now - self._last.get(name, 0) >= every:
            self._last[name] = now
            return True
        return False

    def _loop(self):
        self._start_loopback()
        while not self._stop.is_set():
            for name, every, fn in (("track", TRACK_EVERY, self._read_track),
                                    ("presence", PRESENCE_EVERY, self._read_presence),
                                    ("weather", WEATHER_EVERY, self._read_weather),
                                    ("events", EVENTS_EVERY, self._read_events)):
                if self._due(name, every):
                    try:
                        fn()
                    except Exception as e:  # noqa: BLE001
                        print(f"[wall] {name}: {e}")
            self._stop.wait(0.5)

    def _read_track(self):
        info = now_playing()
        if info is not None:
            self.track = info

    def _read_presence(self):
        try:
            from skills import camera
            eye = getattr(camera, "_eye", None)   # don't start the camera just for this
            self.present = True if not (eye and eye.ready()) else camera.recently_seen(AWAY_AFTER)
        except Exception:  # noqa: BLE001
            self.present = True

    def _read_weather(self):
        import requests

        import config
        home = getattr(config, "HOME_COORDS", None)
        if not home:
            return
        r = requests.get("https://api.open-meteo.com/v1/forecast", timeout=10, params={
            "latitude": home[0], "longitude": home[1], "timezone": "auto",
            "current": "temperature_2m,weather_code,wind_speed_10m,is_day"})
        cur = r.json().get("current", {})
        code = int(cur.get("weather_code", 0))
        self.weather = {"temp": round(cur.get("temperature_2m", 0)), "code": code, "text": weather_text(code),
                        "wind": round(cur.get("wind_speed_10m", 0)), "day": bool(cur.get("is_day", 1))}

    def _read_events(self):
        from skills import calendar_events
        now = datetime.now()
        evs = calendar_events.events_between(now, now + timedelta(days=2))
        out = []
        for begin, all_day, _end, title, _where in evs:
            if isinstance(begin, datetime):
                begin = begin.replace(tzinfo=None)
            else:
                begin = datetime(begin.year, begin.month, begin.day)
            if all_day or begin >= now - timedelta(minutes=10):
                out.append((begin, title))
        self.events = sorted(out)[:5]

    def _start_loopback(self):
        """Real audio-reactive level from what the speakers play (pip install soundcard)."""
        try:
            import numpy as np
            import soundcard as sc
            mic = sc.get_microphone(str(sc.default_speaker().name), include_loopback=True)
        except Exception:  # noqa: BLE001
            return

        def run():
            with mic.recorder(samplerate=22050, blocksize=1024) as rec:
                while not self._stop.is_set():
                    data = rec.record(numframes=735)
                    rms = float(np.sqrt(np.mean(np.square(data)))) if len(data) else 0.0
                    self._level = 0.7 * self._level + 0.3 * min(1.0, rms * 6)
        self._loud = mic
        threading.Thread(target=run, name="wall-loopback", daemon=True).start()


def now_playing():
    """What Windows says is playing (Apple Music, Spotify, a browser...), or None when it can't tell.
    Needs: pip install winrt-runtime winrt-Windows.Media.Control"""
    try:
        import asyncio

        from winrt.windows.media.control import \
            GlobalSystemMediaTransportControlsSessionManager as Manager
    except Exception:  # noqa: BLE001
        return None

    async def read():
        mgr = await Manager.request_async()
        s = mgr.get_current_session()
        if s is None:
            return {}
        props = await s.try_get_media_properties_async()
        tl = s.get_timeline_properties()
        playing = int(s.get_playback_info().playback_status) == 4

        def secs(v):
            try:
                return v.total_seconds()
            except AttributeError:
                return getattr(v, "duration", 0) / 1e7
        return {"title": props.title or "", "artist": props.artist or "", "album": props.album_title or "",
                "position": secs(tl.position), "length": secs(tl.end_time), "playing": playing,
                "read_at": time.time()}
    try:
        return asyncio.run(read())
    except Exception:  # noqa: BLE001
        return None


_CODES = {0: "Clear", 1: "Mostly clear", 2: "Partly cloudy", 3: "Cloudy", 45: "Fog", 48: "Fog",
          51: "Drizzle", 53: "Drizzle", 55: "Drizzle", 61: "Rain", 63: "Rain", 65: "Heavy rain",
          66: "Freezing rain", 67: "Freezing rain", 71: "Snow", 73: "Snow", 75: "Heavy snow", 77: "Snow",
          80: "Showers", 81: "Showers", 82: "Heavy showers", 85: "Snow showers", 86: "Snow showers",
          95: "Thunderstorm", 96: "Thunderstorm", 99: "Thunderstorm"}


def weather_text(code):
    return _CODES.get(int(code), "Cloudy")


def weather_kind(code):
    """'snow', 'rain', 'storm', 'fog', 'cloud' or 'clear' for picking particles."""
    code = int(code)
    if code in (71, 73, 75, 77, 85, 86):
        return "snow"
    if code >= 95:
        return "storm"
    if code >= 51:
        return "rain"
    if code in (45, 48):
        return "fog"
    return "cloud" if code >= 2 else "clear"
