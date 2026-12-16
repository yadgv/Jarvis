"""Shared bits for wall scenes: the base class, particles, the now-playing card, a small clock."""
import math
import random

from projector.wall.pen import mix

CARD_BG = "#0d0f14"


class WallScene:
    """One full-wall picture. update(dt, ctx) moves things; draw(pen, ctx) paints them (0..1 coords)."""
    name = "scene"
    title = "Scene"
    words = ()          # extra spoken names, e.g. ("mc",)

    def __init__(self, seed=7):
        self.rng = random.Random(seed)
        self.t = 0.0

    def enter(self, ctx):
        """Called when the scene comes on the wall."""

    def leave(self, ctx):
        """Called when another scene replaces it."""

    def update(self, dt, ctx):
        self.t += dt

    def draw(self, pen, ctx):
        pen.rect(0, 0, 1, 1, "#000000")

    def command(self, what, ctx):
        """Scene-specific voice command ('next picture', 'start'...). Return a reply or None."""
        return None


class Particles:
    """Falling/rising specks: snow, rain, fireflies, embers. Positions in 0..1."""

    def __init__(self, kind, count, rng=None):
        self.kind = kind
        self.rng = rng or random.Random(3)
        self.p = [self._new(first=True) for _ in range(count)]

    def _new(self, first=False):
        r = self.rng
        y = r.random() if first else (-0.05 if self.kind in ("snow", "rain") else r.random())
        return [r.random(), y, r.uniform(0.6, 1.4), r.random() * 6.28]

    def set_kind(self, kind):
        if kind != self.kind:
            self.kind = kind
            self.p = [self._new(first=True) for _ in self.p]

    def update(self, dt, wind=0.0, boost=0.0):
        for q in self.p:
            x, y, s, ph = q
            if self.kind == "snow":
                q[1] = y + dt * 0.05 * s
                q[0] = x + dt * (0.01 * math.sin(ph + y * 9) + wind * 0.02)
            elif self.kind == "rain":
                q[1] = y + dt * 0.9 * s
                q[0] = x + dt * wind * 0.1
            elif self.kind == "fireflies":
                q[3] = ph + dt * (0.8 + boost)
                q[0] = x + dt * 0.02 * math.cos(ph * 0.7) * s
                q[1] = y + dt * 0.02 * math.sin(ph) * s
            elif self.kind == "embers":
                q[1] = y - dt * (0.08 + 0.15 * boost) * s
                q[0] = x + dt * 0.02 * math.sin(ph + y * 12)
            if q[1] > 1.05 or q[1] < -0.1 or q[0] < -0.05 or q[0] > 1.05:
                q[:] = self._new()
                if self.kind == "embers":
                    q[1] = 1.0

    def draw(self, pen, color="#ffffff", band=(0.0, 1.0), level=0.0):
        lo, hi = band
        for i, (x, y, s, ph) in enumerate(self.p):
            yy = lo + y * (hi - lo)
            if self.kind == "snow":
                pen.rect(x, yy, 0.004 * s, 0.004 * s * pen.aspect, color)
            elif self.kind == "rain":
                pen.line(x, yy, x - 0.003, yy + 0.03 * s, color, 1)
            elif self.kind == "fireflies":
                glow = 0.5 + 0.5 * math.sin(ph * 2)
                if glow > 0.25:
                    pen.circle(x, yy, 0.004 + 0.003 * glow + 0.004 * level, mix("#20301a", color, glow))
            elif self.kind == "embers":
                pen.rect(x, yy, 0.003 * s, 0.003 * s * pen.aspect, mix("#601000", color, y))


def now_playing_card(pen, ctx, x=0.03, y=0.80, accent="#55ff77", w=0.30):
    """Album-art-style card: a square 'cover' with bars that move to the music, title and artist."""
    title, artist = ctx.song()
    if not title:
        return
    h = 0.14
    pen.rect(x, y, w, h, CARD_BG)
    cw = h / pen.aspect          # square cover
    pen.rect(x + 0.006, y + 0.012, cw - 0.012 / pen.aspect, h - 0.024, mix(CARD_BG, accent, 0.25))
    lvl = ctx.level()
    for i in range(5):           # equaliser bars on the cover
        k = 0.3 + 0.7 * abs(math.sin(ctx.t * (2.1 + i * 0.7) + i)) * (0.4 + lvl)
        bh = min(0.09, 0.09 * k)
        bx = x + 0.012 + i * (cw - 0.02) / 5
        pen.rect(bx, y + h - 0.02 - bh, (cw - 0.03) / 6, bh, accent)
    tx = x + cw + 0.012
    pen.text(tx, y + 0.035, _fit(title, 28), size=0.032, color="#ffffff", align="left", bold=True)
    pen.text(tx, y + 0.08, _fit(artist, 34), size=0.024, color="#9aa4b2", align="left")
    tr = ctx.track
    if tr.get("length"):
        frac = max(0.0, min(1.0, tr.get("position", 0) / tr["length"]))
        pen.rect(tx, y + 0.115, w - cw - 0.03, 0.004, "#2a2f3a")
        pen.rect(tx, y + 0.115, (w - cw - 0.03) * frac, 0.004, accent)


def corner_clock(pen, ctx, color="#e8e8e8"):
    pen.text(0.97, 0.05, ctx.now().strftime("%I:%M").lstrip("0"), size=0.05, color=color, align="right", bold=True)


def _fit(s, n):
    s = s or ""
    return s if len(s) <= n else s[:n - 1] + "…"
