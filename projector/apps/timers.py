"""Timers, a stopwatch and a Pomodoro, drawn as glowing rings.

Tap a timer to pause/resume. When one ends it flashes and Hikari says so.
"""
import math

from projector.apps import hooks
from projector.apps.base import DeskObject, CYAN, GREEN, ORANGE, RED, WHITE, mix, glow_poly


def fmt(secs):
    secs = max(int(math.ceil(secs)), 0)
    h, rem = divmod(secs, 3600)
    m, s = divmod(rem, 60)
    return "%d:%02d:%02d" % (h, m, s) if h else "%d:%02d" % (m, s)


def ring(c, cx, cy, r, frac, color, width=6, steps=64):
    """Arc from 12 o'clock clockwise; r is a fraction of height."""
    asp = getattr(c, "aspect", 16 / 9.0)
    c.circle(cx, cy, r, color=mix(color, f=0.82), width=width)
    frac = min(max(frac, 0.0), 1.0)
    if frac <= 0:
        return
    n = max(int(steps * frac), 2)
    pts = []
    for i in range(n + 1):
        a = -math.pi / 2 + 2 * math.pi * frac * i / n
        pts.append((cx + math.cos(a) * r / asp, cy + math.sin(a) * r))
    glow_poly(c, pts, color, width=width)


class Timer(DeskObject):
    kind = "timer"
    title = "Timer"
    color = CYAN
    default_size = (0.16, 0.22)

    def setup(self, seconds=300, name="", **_):
        self.total = float(seconds or 300)
        self.name = name or ""
        self.title = (name or "Timer").capitalize()
        self.ends = self.now() + self.total
        self.paused_left = None
        self.rang = False

    def left(self):
        if self.paused_left is not None:
            return self.paused_left
        return max(self.ends - self.now(), 0.0)

    def on_tap(self, lx, ly):
        if self.rang:                      # tap a finished timer to restart it
            self.setup(seconds=self.total, name=self.name)
        elif self.paused_left is None:
            self.paused_left = self.left()
        else:
            self.ends = self.now() + self.paused_left
            self.paused_left = None
        return True

    def update(self, dt=0):
        if not self.rang and self.paused_left is None and self.left() <= 0:
            self.rang = True
            hooks.call("announce", "Sir, your %s is done." % (self.name + " timer" if self.name else "timer"))

    def draw_content(self, c, x, y, w, h):
        self.update()
        left = self.left()
        col = self.color
        if self.rang:
            col = RED if int(self.now() * 2) % 2 == 0 else ORANGE
        elif self.paused_left is not None:
            col = mix(self.color, f=0.45)
        r = min(w * getattr(c, "aspect", 16 / 9.0), h) * 0.42
        cx, cy = x + w / 2, y + h / 2
        ring(c, cx, cy, r, left / self.total if self.total else 0, col)
        c.text(cx, cy, "Done" if self.rang else fmt(left), size=r * 0.5, color=WHITE, bold=True)
        if self.paused_left is not None:
            c.text(cx, cy + r * 0.45, "paused", size=r * 0.2, color=col)

    def state(self):
        return {"total": self.total, "left": self.left(), "paused": self.paused_left is not None, "name": self.name,
                "rang": self.rang}

    def load_state(self, s):
        self.total = float(s.get("total", self.total))
        self.name = s.get("name", self.name)
        self.rang = bool(s.get("rang"))
        left = float(s.get("left", self.total))
        if s.get("paused"):
            self.paused_left = left
        else:
            self.paused_left = None
            self.ends = self.now() + left

    def label(self):
        return "a %s timer with %s left" % (self.name, fmt(self.left())) if self.name else "a timer with %s left" % fmt(self.left())


class Stopwatch(DeskObject):
    kind = "stopwatch"
    title = "Stopwatch"
    color = GREEN
    default_size = (0.16, 0.2)

    def setup(self, **_):
        self.start = None
        self.held = 0.0
        self.laps = []

    def elapsed(self):
        return self.held + (self.now() - self.start if self.start is not None else 0.0)

    def on_tap(self, lx, ly):
        if ly > 0.78 and self.start is not None:     # bottom strip = lap
            self.laps.append(self.elapsed())
            return True
        if self.start is None:
            self.start = self.now()
        else:
            self.held = self.elapsed()
            self.start = None
        return True

    def on_fist(self):
        self.setup()
        return True

    def draw_content(self, c, x, y, w, h):
        e = self.elapsed()
        r = min(w * getattr(c, "aspect", 16 / 9.0), h) * 0.38
        cx, cy = x + w / 2, y + h * 0.42
        ring(c, cx, cy, r, (e % 60) / 60.0, self.color if self.start is not None else mix(self.color, f=0.4))
        c.text(cx, cy, "%s.%d" % (fmt(int(e)), int(e * 10) % 10), size=r * 0.42, color=WHITE, bold=True)
        c.text(cx, y + h * 0.9, "lap" if self.start is not None else ("lap %d" % len(self.laps) if self.laps else "tap to start"),
               size=h * 0.08, color=mix(self.color, f=0.3))

    def state(self):
        return {"held": self.elapsed(), "laps": self.laps}

    def load_state(self, s):
        self.held = float(s.get("held", 0))
        self.laps = list(s.get("laps", []))
        self.start = None


class Pomodoro(Timer):
    """25 min focus, 5 min break, every 4th break 15 min. Tap to pause."""
    kind = "pomodoro"
    title = "Pomodoro"
    color = ORANGE

    def setup(self, focus_min=25, break_min=5, **_):
        self.focus_min, self.break_min = float(focus_min or 25), float(break_min or 5)
        self.round = 1
        self.phase = "focus"
        Timer.setup(self, seconds=self.focus_min * 60, name="focus")
        self.title = "Pomodoro"

    def update(self, dt=0):
        if self.paused_left is None and self.left() <= 0 and not self.rang:
            if self.phase == "focus":
                long_break = self.round % 4 == 0
                self.phase = "break"
                self.total = (15 if long_break else self.break_min) * 60
                hooks.call("announce", "Focus round %d done, sir. Take a %d minute break." % (self.round, self.total // 60))
            else:
                self.round += 1
                self.phase = "focus"
                self.total = self.focus_min * 60
                hooks.call("announce", "Break's over, sir. Round %d." % self.round)
            self.name = self.phase
            self.ends = self.now() + self.total

    def draw_content(self, c, x, y, w, h):
        self.color = ORANGE if self.phase == "focus" else GREEN
        Timer.draw_content(self, c, x, y, w * 1.0, h * 0.86)
        dots = "".join("●" if i < (self.round - 1) % 4 + (1 if self.phase == "break" else 0) else "○" for i in range(4))
        c.text(x + w / 2, y + h * 0.93, "%s  %s" % (self.phase, dots), size=h * 0.08, color=self.color)

    def state(self):
        s = Timer.state(self)
        s.update(phase=self.phase, round=self.round, focus_min=self.focus_min, break_min=self.break_min)
        return s

    def load_state(self, s):
        self.phase = s.get("phase", "focus")
        self.round = int(s.get("round", 1))
        self.focus_min = float(s.get("focus_min", 25))
        self.break_min = float(s.get("break_min", 5))
        Timer.load_state(self, s)

    def label(self):
        return "a pomodoro (%s, round %d, %s left)" % (self.phase, self.round, fmt(self.left()))
