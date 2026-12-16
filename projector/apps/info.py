"""Clock, weather and calendar panels."""
import math
import time

from projector.apps import hooks
from projector.apps.base import DeskObject, CYAN, ORANGE, WHITE, YELLOW, PURPLE, mix, glow_line


class Clock(DeskObject):
    """Analog ring with ticks plus the digital time and date."""
    kind = "clock"
    title = "Clock"
    color = CYAN
    default_size = (0.16, 0.24)

    def setup(self, analog=True, **_):
        self.analog = bool(analog)

    def on_tap(self, lx, ly):
        self.analog = not self.analog
        return True

    def draw_content(self, c, x, y, w, h):
        t = time.localtime(self.now())
        asp = getattr(c, "aspect", 16 / 9.0)
        if not self.analog:
            c.text(x + w / 2, y + h * 0.42, time.strftime("%H:%M", t), size=h * 0.32, color=WHITE, bold=True)
            c.text(x + w / 2, y + h * 0.75, time.strftime("%a %d %b", t), size=h * 0.11, color=self.color)
            return
        r = min(w * asp, h * 0.8) * 0.46
        cx, cy = x + w / 2, y + h * 0.44
        c.circle(cx, cy, r, color=mix(self.color, f=0.7), width=6)
        c.circle(cx, cy, r, color=self.color, width=2)
        for i in range(60):
            a = 2 * math.pi * i / 60 - math.pi / 2
            r1 = r * (0.82 if i % 5 == 0 else 0.9)
            c.line(cx + math.cos(a) * r1 / asp, cy + math.sin(a) * r1, cx + math.cos(a) * r * 0.97 / asp,
                   cy + math.sin(a) * r * 0.97, color=self.color if i % 5 == 0 else mix(self.color, f=0.5),
                   width=2 if i % 5 == 0 else 1)
        sec = t.tm_sec + (self.now() % 1)
        hands = [((t.tm_hour % 12 + t.tm_min / 60.0) / 12, 0.5, WHITE, 4), ((t.tm_min + sec / 60.0) / 60, 0.75, WHITE, 3),
                 (sec / 60.0, 0.85, ORANGE, 1)]
        for frac, ln, col, wd in hands:
            a = 2 * math.pi * frac - math.pi / 2
            glow_line(c, cx, cy, cx + math.cos(a) * r * ln / asp, cy + math.sin(a) * r * ln, col, width=wd)
        c.text(x + w / 2, y + h * 0.92, time.strftime("%H:%M  %a %d", t), size=h * 0.09, color=self.color)

    def state(self):
        return {"analog": self.analog}

    def load_state(self, s):
        self.analog = bool(s.get("analog", True))


def _weather_parts(text):
    """Pull a temperature and a short condition out of Hikari's weather sentence."""
    import re
    if not text:
        return "--", "no weather"
    m = re.search(r"(-?\d+(?:\.\d+)?)\s*(?:°|degrees)", text)
    temp = (str(int(round(float(m.group(1))))) + "°") if m else "--"
    low = text.lower()
    for word in ("thunder", "snow", "rain", "drizzle", "fog", "overcast", "cloud", "clear", "sun"):
        if word in low:
            return temp, {"cloud": "cloudy", "sun": "sunny", "thunder": "storms"}.get(word, word)
    return temp, text.split(".")[0][:24]


def weather_icon(c, cx, cy, r, cond, asp=16 / 9.0):
    if cond in ("sunny", "clear"):
        c.circle(cx, cy, r * 0.5, color=YELLOW, width=3)
        for i in range(8):
            a = math.pi * i / 4
            c.line(cx + math.cos(a) * r * 0.7 / asp, cy + math.sin(a) * r * 0.7, cx + math.cos(a) * r / asp,
                   cy + math.sin(a) * r, color=YELLOW, width=2)
        return
    col = WHITE if cond != "storms" else PURPLE
    for dx, dy, rr in ((-0.35, 0.1, 0.4), (0.1, -0.1, 0.5), (0.45, 0.12, 0.35)):
        c.circle(cx + dx * r / asp, cy + dy * r, rr * r, color=col, width=2)
    if cond in ("rain", "drizzle", "storms"):
        for i in range(-1, 2):
            c.line(cx + i * r * 0.35 / asp, cy + r * 0.6, cx + (i * 0.35 - 0.12) * r / asp, cy + r * 0.95, color=CYAN, width=2)
    if cond == "snow":
        for i in range(-1, 2):
            c.circle(cx + i * r * 0.35 / asp, cy + r * 0.8, r * 0.06, color=WHITE, fill=WHITE)


class Weather(DeskObject):
    kind = "weather"
    title = "Weather"
    color = CYAN
    default_size = (0.18, 0.18)

    def draw_content(self, c, x, y, w, h):
        text = hooks.call("weather")
        temp, cond = _weather_parts(text if isinstance(text, str) else "")
        asp = getattr(c, "aspect", 16 / 9.0)
        weather_icon(c, x + w * 0.28, y + h * 0.42, min(w * asp * 0.2, h * 0.3), cond, asp)
        c.text(x + w * 0.72, y + h * 0.42, temp, size=h * 0.34, color=WHITE, bold=True)
        c.text(x + w / 2, y + h * 0.86, cond, size=h * 0.12, color=self.color)


class Calendar(DeskObject):
    kind = "calendar"
    title = "Next up"
    color = PURPLE
    default_size = (0.22, 0.24)

    def draw_content(self, c, x, y, w, h):
        events = hooks.call("events") or []
        if not events:
            c.text(x + w / 2, y + h / 2, "Nothing in the next day", size=min(0.022, h / 7), color=mix(self.color, f=0.3))
            return
        rh = min(h / max(len(events), 1), 0.05)
        for i, (when, title) in enumerate(events):
            ry = y + rh * (i + 0.5)
            c.text(x + 0.01, ry, when, size=rh * 0.45, color=self.color, align="left", bold=True)
            c.text(x + 0.065, ry, title[:40], size=rh * 0.45, color=WHITE, align="left")
