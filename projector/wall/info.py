"""Useful wall scenes: big clock, weather, calendar glance, lyrics, Pomodoro focus wall, photo slideshow."""
import math
import os
import random
import threading
import time

from projector.wall.base import Particles, WallScene, corner_clock, now_playing_card
from projector.wall.context import weather_kind
from projector.wall.pen import mix


class Clock(WallScene):
    name = "clock"
    title = "Clock"
    words = ("ambient clock", "time")

    def draw(self, pen, ctx):
        pen.rect(0, 0, 1, 1, "#000000")
        now = ctx.now()
        sec = now.second + now.microsecond / 1e6
        pts = [(0.5 + 0.2 / pen.aspect * math.sin(a / 60 * 2 * math.pi), 0.47 - 0.2 * math.cos(a / 60 * 2 * math.pi))
               for a in [i * sec / 40 for i in range(41)]]
        pen.path(pts, "#3b2a66", 4)                       # seconds arc
        pen.text(0.5, 0.45, now.strftime("%I:%M").lstrip("0"), size=0.2, color="#e9e4ff", bold=True)
        pen.text(0.5, 0.62, now.strftime("%A, %B %d").replace(" 0", " "), size=0.045, color="#8a84a8")
        w = ctx.weather
        if w:
            pen.text(0.5, 0.7, f"{w['temp']}°  {w['text']}", size=0.035, color="#6c6688")
        if ctx.events:
            when, title = ctx.events[0]
            pen.text(0.5, 0.78, f"Next: {title} at {when.strftime('%I:%M %p').lstrip('0')}", size=0.03,
                     color="#6c6688")
        now_playing_card(pen, ctx, accent="#9d7bff")


class Weather(WallScene):
    name = "weather"
    title = "Weather"
    words = ("forecast",)

    def __init__(self, seed=31):
        super().__init__(seed)
        self.fx = Particles("snow", 80, self.rng)

    def update(self, dt, ctx):
        super().update(dt, ctx)
        kind = weather_kind(ctx.weather.get("code", 0)) if ctx.weather else "clear"
        if kind in ("snow", "rain", "storm"):
            self.fx.set_kind("rain" if kind == "storm" else kind)
            self.fx.update(dt, wind=ctx.weather.get("wind", 0) / 40)

    def draw(self, pen, ctx):
        w = ctx.weather
        kind = weather_kind(w.get("code", 0)) if w else "clear"
        day = w.get("day", True) if w else True
        top = {"clear": "#0b2a55", "cloud": "#1a2230", "fog": "#22262c"}.get(kind, "#0d1420")
        if not day:
            top = mix(top, "#000000", 0.6)
        for i in range(6):
            pen.rect(0, i / 6, 1, 1 / 6 + 0.002, mix(top, "#000000", i / 6))
        if kind == "clear":
            pen.circle(0.78, 0.3, 0.12, "#3a3410" if day else "#1c2230")
            pen.circle(0.78, 0.3, 0.08, "#ffd84a" if day else "#cfd8e6")
        elif kind in ("cloud", "fog"):
            for i, (x, y) in enumerate(((0.72, 0.3), (0.8, 0.27), (0.86, 0.31))):
                pen.circle(x + 0.01 * math.sin(self.t * 0.2 + i), y, 0.08, "#4a5262")
        elif kind == "storm" and int(self.t * 3) % 23 == 0:
            pen.rect(0, 0, 1, 1, "#20263a")                   # lightning flash
        if kind in ("snow", "rain", "storm"):
            self.fx.draw(pen, "#ffffff" if kind == "snow" else "#7f96c0")
        if not w:
            pen.text(0.5, 0.5, "Getting the weather…", size=0.05, color="#8090a0")
            return
        pen.text(0.25, 0.4, f"{w['temp']}°", size=0.25, color="#ffffff", bold=True)
        pen.text(0.25, 0.6, w["text"], size=0.06, color="#c8d2e0")
        pen.text(0.25, 0.68, f"Wind {w['wind']} km/h", size=0.035, color="#8090a0")
        corner_clock(pen, ctx)


class Calendar(WallScene):
    name = "calendar"
    title = "Calendar"
    words = ("agenda", "schedule", "my day")

    def draw(self, pen, ctx):
        pen.rect(0, 0, 1, 1, "#05060a")
        now = ctx.now()
        pen.text(0.08, 0.14, now.strftime("%A"), size=0.09, color="#ffffff", align="left", bold=True)
        pen.text(0.08, 0.24, now.strftime("%B %d").replace(" 0", " "), size=0.045, color="#7f8aa0", align="left")
        if not ctx.events:
            pen.text(0.08, 0.42, "Nothing coming up. Free day.", size=0.045, color="#9aa4b2", align="left")
        for i, (when, title) in enumerate(ctx.events[:5]):
            y = 0.38 + i * 0.11
            mins = (when - now).total_seconds() / 60
            soon = 0 <= mins <= 60
            pen.rect(0.08, y - 0.035, 0.006, 0.07, "#ff7a59" if soon else "#5865f2")
            day = "Today" if when.date() == now.date() else when.strftime("%a")
            pen.text(0.1, y, f"{day} {when.strftime('%I:%M %p').lstrip('0')}", size=0.032, color="#9aa4b2",
                     align="left")
            pen.text(0.3, y, title[:48], size=0.04, color="#ffffff", align="left", bold=soon)
            if soon:
                pen.text(0.92, y, f"in {int(mins)} min", size=0.035, color="#ff7a59", align="right", bold=True)
        corner_clock(pen, ctx)


class Lyrics(WallScene):
    """Lyrics of the song that's playing, from lrclib.net (free, no key). Synced when it can be."""
    name = "lyrics"
    title = "Lyrics"
    words = ("song lyrics", "karaoke")

    def __init__(self, seed=33):
        super().__init__(seed)
        self.for_song = None
        self.synced = []      # [(seconds, line)]
        self.plain = []
        self.busy = False

    def _fetch(self, title, artist):
        self.busy = True
        try:
            import requests
            r = requests.get("https://lrclib.net/api/get", timeout=10,
                             params={"track_name": title, "artist_name": artist},
                             headers={"User-Agent": "Hikari wall (personal)"})
            if r.status_code == 404:
                r = requests.get("https://lrclib.net/api/search", timeout=10, params={"q": f"{title} {artist}"},
                                 headers={"User-Agent": "Hikari wall (personal)"})
                found = (r.json() or [None])[0] if r.ok else None
            else:
                found = r.json() if r.ok else None
            found = found or {}
            self.synced = parse_lrc(found.get("syncedLyrics") or "")
            self.plain = [ln for ln in (found.get("plainLyrics") or "").splitlines()]
        except Exception as e:  # noqa: BLE001
            print(f"[wall] lyrics: {e}")
            self.synced, self.plain = [], []
        finally:
            self.busy = False

    def update(self, dt, ctx):
        super().update(dt, ctx)
        song = ctx.song()
        if song[0] and song != self.for_song and not self.busy:
            self.for_song = song
            self.synced, self.plain = [], []
            threading.Thread(target=self._fetch, args=song, daemon=True).start()

    def draw(self, pen, ctx):
        pen.rect(0, 0, 1, 1, "#000000")
        title, artist = ctx.song()
        if not title:
            pen.text(0.5, 0.5, "Play a song and its lyrics show up here.", size=0.04, color="#6c6688")
            return
        pen.text(0.5, 0.08, f"{title} · {artist}", size=0.03, color="#6c6688")
        tr = ctx.track
        if self.synced and tr.get("length"):
            pos = tr.get("position", 0) + (time.time() - tr.get("read_at", time.time()) if tr.get("playing") else 0)
            i = current_line(self.synced, pos)
            for d in (-2, -1, 0, 1, 2):
                j = i + d
                if 0 <= j < len(self.synced):
                    pen.text(0.5, 0.5 + d * 0.1, self.synced[j][1], size=0.06 if d == 0 else 0.04,
                             color="#ffffff" if d == 0 else "#4a4660", bold=d == 0)
            return
        lines = [ln for ln in self.plain if ln.strip()]
        if not lines:
            pen.text(0.5, 0.5, "Looking for the lyrics…" if self.busy else "No lyrics found for this one.",
                     size=0.04, color="#6c6688")
            return
        top = int(self.t / 4) % max(1, len(lines))    # plain lyrics: a slow scroll, 4 s a line
        for k in range(7):
            j = top + k
            if j < len(lines):
                pen.text(0.5, 0.22 + k * 0.1, lines[j], size=0.045, color="#ffffff" if k == 2 else "#7a7494",
                         bold=k == 2)


def parse_lrc(text):
    out = []
    for line in text.splitlines():
        while line.startswith("["):
            close = line.find("]")
            if close < 0:
                break
            stamp, line = line[1:close], line[close + 1:]
            try:
                m, s = stamp.split(":")
                out.append((int(m) * 60 + float(s), None))
            except ValueError:
                continue
        # give every stamp on this line its words
        for k in range(len(out) - 1, -1, -1):
            if out[k][1] is not None:
                break
            out[k] = (out[k][0], line.strip())
    return sorted((t, ln) for t, ln in out if ln is not None)


def current_line(synced, pos):
    i = 0
    for k, (t, _) in enumerate(synced):
        if t <= pos:
            i = k
        else:
            break
    return i


class Pomodoro(WallScene):
    """Focus wall: 25 min work / 5 min break by default, a big ring that empties."""
    name = "pomodoro"
    title = "Focus wall"
    words = ("focus wall", "focus", "study timer", "pomodoro timer")
    WORK, BREAK = 25 * 60, 5 * 60

    def __init__(self, seed=34):
        super().__init__(seed)
        self.phase = "work"
        self.left = self.WORK
        self.done = 0
        self.running = False

    def enter(self, ctx):
        if not self.running:
            self.start()

    def start(self, minutes=None):
        self.phase, self.left, self.running = "work", (minutes or self.WORK / 60) * 60, True

    def command(self, what, ctx):
        w = what.lower()
        if "pause" in w or "stop" in w:
            self.running = False
            return "Focus timer paused."
        if "resume" in w or "continue" in w:
            self.running = True
            return "Focus timer back on."
        if "start" in w or "restart" in w or "reset" in w:
            nums = [int(n) for n in w.split() if n.isdigit()]
            self.start(nums[0] if nums else None)
            return f"Focus for {int(self.left // 60)} minutes. Go."
        return None

    def update(self, dt, ctx):
        super().update(dt, ctx)
        if not self.running:
            return
        self.left -= dt
        if self.left <= 0:
            if self.phase == "work":
                self.done += 1
                self.phase, self.left = "break", self.BREAK
            else:
                self.phase, self.left = "work", self.WORK

    def draw(self, pen, ctx):
        pen.rect(0, 0, 1, 1, "#000000")
        total = self.WORK if self.phase == "work" else self.BREAK
        frac = max(0.0, min(1.0, self.left / total))
        col = "#ff5d73" if self.phase == "work" else "#3ddc97"
        n = 60
        ring = [(0.5 + 0.28 / pen.aspect * math.sin(i / n * 2 * math.pi),
                 0.48 - 0.28 * math.cos(i / n * 2 * math.pi)) for i in range(n + 1)]
        pen.path(ring, "#1a1a22", 14)
        k = max(2, int(n * frac) + 1)
        pen.path(ring[:k], col, 14)
        m, s = divmod(int(max(0, self.left)), 60)
        pen.text(0.5, 0.46, f"{m:02d}:{s:02d}", size=0.16, color="#ffffff", bold=True)
        label = ("Focus" if self.phase == "work" else "Break") + ("" if self.running else " (paused)")
        pen.text(0.5, 0.6, label, size=0.05, color=col)
        pen.text(0.5, 0.88, "●" * (self.done % 4) + "○" * (4 - self.done % 4), size=0.04, color="#5a5a6a")
        now_playing_card(pen, ctx, accent=col)
        corner_clock(pen, ctx, "#6a6a7a")


class Slideshow(WallScene):
    """Photos from a folder (config WALL_PHOTOS, else Pictures), one every 12 s, fading in and out."""
    name = "photos"
    title = "Photo slideshow"
    words = ("slideshow", "photo slideshow", "pictures", "my photos")
    EVERY = 12.0
    FADE = 1.5
    EXT = (".jpg", ".jpeg", ".png", ".webp", ".bmp")

    def __init__(self, seed=35):
        super().__init__(seed)
        self.files, self.i, self.img, self.since, self.loading = [], -1, None, 0.0, False
        self.size = (1280, 720)

    def _folder(self):
        import config
        return os.path.expanduser(getattr(config, "WALL_PHOTOS", "") or os.path.join("~", "Pictures"))

    def enter(self, ctx):
        def scan():
            files = []
            for root, _dirs, names in os.walk(self._folder()):
                files += [os.path.join(root, n) for n in names if n.lower().endswith(self.EXT)]
                if len(files) > 3000:
                    break
            random.shuffle(files)
            self.files = files
            self._next()
        threading.Thread(target=scan, daemon=True).start()

    def command(self, what, ctx):
        if "next" in what.lower():
            self._next()
            return "Next photo."
        return None

    def _next(self):
        if not self.files or self.loading:
            return
        self.loading = True
        self.i = (self.i + 1) % len(self.files)

        def load(path):
            try:
                from PIL import Image, ImageOps
                img = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
                img = ImageOps.pad(img, self.size, color=(0, 0, 0))   # fit, black bars
                self.img, self.since = img, 0.0
            except Exception as e:  # noqa: BLE001
                print(f"[wall] photo {path}: {e}")
            finally:
                self.loading = False
        threading.Thread(target=load, args=(self.files[self.i],), daemon=True).start()

    def update(self, dt, ctx):
        super().update(dt, ctx)
        self.since += dt
        if self.since > self.EVERY:
            self._next()

    def draw(self, pen, ctx):
        self.size = (int(getattr(pen.c, "width", 1280)), int(getattr(pen.c, "height", 720)))
        pen.rect(0, 0, 1, 1, "#000000")
        if self.img is None:
            pen.text(0.5, 0.5, "Looking for photos…" if not self.files else "Loading…", size=0.04, color="#6c6688")
            return
        fade = min(1.0, self.since / self.FADE, max(0.0, (self.EVERY - self.since) / self.FADE))
        old = pen.k
        pen.k = old * fade
        pen.image(0, 0, 1, 1, self.img)
        pen.k = old
        corner_clock(pen, ctx)
