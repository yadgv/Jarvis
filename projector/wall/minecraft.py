"""Minecraft wall: ziad's favourite. Music plus a blocky world on the wall.

Two looks ("change the scene" flips between them):
- MinecraftWorld: a hand-drawn pixel world that slowly scrolls (3 parallax
  layers of block hills, trees, square sun and moon, flat clouds), with a
  day/night cycle, stars, and snow/rain/fireflies.
- MinecraftArt: his own picture (config WALL_MINECRAFT_IMAGE, default the cabin
  in assets/wall/), or generated Minecraft-style pictures (art.py, cached) when
  that's set to "", with the now-playing card on top.
Both show the now-playing card with bars that move to the music.
"""
import math

from projector.wall import art
from projector.wall.base import Particles, WallScene, corner_clock, now_playing_card
from projector.wall.context import weather_kind
from projector.wall.pen import mix

CYCLE = 20 * 60          # seconds for a full day + night
ART_EVERY = 4 * 60       # seconds per picture
BLOCK = 0.025            # block width (fraction of the wall width)

# sky (top, bottom) at dawn, noon, dusk, midnight
SKY = [("#3a4a8c", "#f0a070"), ("#4a86e8", "#a8d0ff"), ("#2b2a6b", "#f07848"), ("#04060f", "#0d1430")]
LAYERS = [  # (speed, base height, roughness, top colour, body colour)
    (0.004, 0.52, 7, "#5d7d9a", "#4b6680"),
    (0.010, 0.64, 5, "#3f7f3a", "#2f5e2c"),
    (0.022, 0.78, 3, "#5fae3c", "#79553a"),
]


def noise(i, seed):
    """Smooth-ish 1D value noise for block column i (deterministic, infinite)."""
    def h(n):
        n = (n * 374761393 + seed * 668265263) & 0xFFFFFFFF
        n = (n ^ (n >> 13)) * 1274126177 & 0xFFFFFFFF
        return (n & 0xFFFF) / 65535.0
    a, b = h(i // 4), h(i // 4 + 1)
    t = (i % 4) / 4.0
    t = t * t * (3 - 2 * t)
    return a + (b - a) * t + 0.3 * (h(i) - 0.5)


def day_phase(t):
    return (t % CYCLE) / CYCLE


def sky_colors(phase):
    i = int(phase * 4) % 4
    f = phase * 4 - int(phase * 4)
    a, b = SKY[i], SKY[(i + 1) % 4]
    return mix(a[0], b[0], f), mix(a[1], b[1], f)


def daylight(phase):
    """1 at noon, ~0.2 at midnight."""
    return 0.6 + 0.4 * math.cos((phase - 0.25) * 2 * math.pi)


class MinecraftWorld(WallScene):
    name = "minecraft world"
    title = "Minecraft world"
    words = ("pixel world", "blocky world", "mc world", "day and night")

    def __init__(self, seed=11):
        super().__init__(seed)
        self.t = CYCLE * 0.05            # start in the morning
        self.scroll = 0.0
        self.weather = Particles("snow", 70, self.rng)
        self.flies = Particles("fireflies", 18, self.rng)
        self.stars = [(self.rng.random(), self.rng.random() * 0.5, self.rng.random()) for _ in range(40)]
        self.clouds = [(self.rng.random() * 1.4, 0.06 + self.rng.random() * 0.14, 0.06 + self.rng.random() * 0.1)
                       for _ in range(6)]
        self.forced = None               # "snow" / "rain" / "clear" when he asks

    def command(self, what, ctx):
        w = what.lower()
        for k in ("snow", "rain", "clear"):
            if k in w:
                self.forced = k
                return f"Okay, {k} on the wall." if k != "clear" else "Clear skies."
        if "night" in w:
            self.t = CYCLE * 0.72
            return "Night time."
        if "day" in w or "morning" in w:
            self.t = CYCLE * 0.12
            return "Daytime."
        return None

    def _particle_kind(self, ctx):
        if self.forced:
            return self.forced
        k = weather_kind(ctx.weather.get("code", 71)) if ctx.weather else "snow"
        return {"storm": "rain", "fog": "clear", "cloud": "clear"}.get(k, k)

    def update(self, dt, ctx):
        super().update(dt, ctx)
        self.scroll += dt
        kind = self._particle_kind(ctx)
        if kind != "clear":
            self.weather.set_kind(kind)
            self.weather.update(dt, wind=0.2)
        self.flies.update(dt, boost=ctx.level())
        self.clouds = [((x + dt * 0.006) % 1.4, y, w) for x, y, w in self.clouds]

    def draw(self, pen, ctx):
        ph = day_phase(self.t)
        light = daylight(ph)
        night = max(0.0, min(1.0, (0.55 - light) / 0.3 + 0.5)) if light < 0.7 else 0.0
        top, bottom = sky_colors(ph)
        for i in range(8):                       # banded sky (cheap gradient)
            pen.rect(0, i / 8 * 0.8, 1, 0.8 / 8 + 0.002, mix(top, bottom, i / 7))
        if night > 0:
            for x, y, tw in self.stars:
                twinkle = 0.6 + 0.4 * math.sin(self.t * 1.5 + tw * 9)
                pen.rect(x, y, 0.002, 0.002 * pen.aspect, mix(top, "#ffffff", night * twinkle))
        self._sun_moon(pen, ph)
        for x, y, w in self.clouds:               # flat Minecraft clouds
            pen.rect(x - 0.2, y, w, 0.025, mix("#ffffff", "#5a6070", 1 - light))
        for li, (speed, base, rough, top_c, body_c) in enumerate(LAYERS):
            self._hills(pen, li, speed, base, rough, mix("#0a0d18", top_c, light), mix("#05070d", body_c, light))
        kind = self._particle_kind(ctx)
        if kind != "clear":
            self.weather.draw(pen, "#ffffff" if kind == "snow" else "#9fb4d8")
        if night > 0.3:
            self.flies.draw(pen, "#d8ff6a", band=(0.45, 0.95), level=ctx.level())
        now_playing_card(pen, ctx, accent="#55ff77")
        corner_clock(pen, ctx)

    def _sun_moon(self, pen, ph):
        ang = (ph - 0.0) * 2 * math.pi           # sun rises at dawn (0), sets at dusk (0.5)
        sx, sy = 0.5 - 0.42 * math.cos(ang), 0.7 - 0.6 * math.sin(ang)
        mx, my = 0.5 + 0.42 * math.cos(ang), 0.7 + 0.6 * math.sin(ang)
        s = 0.06
        if sy < 0.75:
            pen.rect(sx - s / 2, sy - s * pen.aspect / 2, s, s * pen.aspect, "#fff3a0")
            pen.rect(sx - s / 4, sy - s * pen.aspect / 4, s / 2, s * pen.aspect / 2, "#ffffff")
        if my < 0.75:
            pen.rect(mx - s / 2, my - s * pen.aspect / 2, s, s * pen.aspect, "#dfe6f0")
            pen.rect(mx - s / 6, my - s * pen.aspect / 6, s / 4, s * pen.aspect / 4, "#aab4c4")

    def _hills(self, pen, layer, speed, base, rough, top_c, body_c):
        off = self.scroll * speed / BLOCK
        first = int(off)
        frac = off - first
        bh = BLOCK * pen.aspect                  # square blocks
        pts_top, trees = [], []
        for c in range(int(1 / BLOCK) + 2):
            i = first + c
            hgt = base - int(noise(i, layer + 1) * rough) * bh
            x0 = (c - frac) * BLOCK
            pts_top += [(x0, hgt), (x0 + BLOCK, hgt)]
            if layer == 2 and noise(i * 7, 99) > 0.93:
                trees.append((x0, hgt))
        poly = pts_top + [(pts_top[-1][0], 1.0), (pts_top[0][0], 1.0)]
        pen.poly(poly, body_c)
        if layer == 2:                            # grass strip on top of the dirt
            grass = pts_top + [(x, y + bh * 0.35) for x, y in reversed(pts_top)]
            pen.poly(grass, top_c)
            for x0, y in trees:
                pen.rect(x0 + BLOCK * 0.3, y - bh * 3, BLOCK * 0.4, bh * 3, mix(body_c, "#000000", 0.2))
                pen.rect(x0 - BLOCK, y - bh * 5, BLOCK * 3, bh * 2.2, mix(top_c, "#000000", 0.35))


class MinecraftArt(MinecraftWorld):
    """His own picture(s) (WALL_MINECRAFT_IMAGE); else generated Minecraft-style pictures,
    falling back to the drawn world until one is ready."""
    name = "minecraft"
    title = "Minecraft pictures"
    words = ("minecraft picture", "minecraft image", "minecraft art", "minecraft music", "mc")

    def __init__(self, seed=13):
        super().__init__(seed)
        self.names = list(art.MINECRAFT)
        self.i = 0
        self.since = 0.0
        self.img = None
        self.img_for = None
        self.own = art.own_pictures()

    def enter(self, ctx):
        if not self.own:
            art.warm_all()

    def command(self, what, ctx):
        if any(w in what.lower() for w in ("next", "another", "different", "new")):
            self._advance()
            return "New picture."
        return super().command(what, ctx)

    def _advance(self):
        if self.own:
            self.i = (self.i + 1) % len(self.own)
            self.since, self.img_for = 0.0, None
            return
        ready = [n for n in self.names if art.cached(n)]
        if ready:
            cur = self.names[self.i % len(self.names)]
            nxt = ready[(ready.index(cur) + 1) % len(ready)] if cur in ready else ready[0]
            self.i = self.names.index(nxt)
        self.since = 0.0
        self.img_for = None

    def update(self, dt, ctx):
        super().update(dt, ctx)
        self.since += dt
        if self.since > ART_EVERY:
            self._advance()

    def _draw_own(self, pen, ctx):
        path = self.own[self.i % len(self.own)]
        if self.img_for != path:
            size = (int(getattr(pen.c, "width", 1280)), int(getattr(pen.c, "height", 720)))
            self.img = art.load_file(path, size)
            self.img_for = path
        if self.img is None:
            return MinecraftWorld.draw(self, pen, ctx)
        pen.image(0, 0, 1, 1, self.img)     # his picture as-is (no weather on an indoor scene)
        now_playing_card(pen, ctx, accent="#55ff77")
        corner_clock(pen, ctx)

    def draw(self, pen, ctx):
        if self.own:
            return self._draw_own(pen, ctx)
        name = self.names[self.i % len(self.names)]
        if self.img_for != name:
            size = (int(getattr(pen.c, "width", 1280)), int(getattr(pen.c, "height", 720)))
            self.img = art.load(name, size)
            self.img_for = name if self.img is not None else None
            if self.img is None:
                art.ensure(name)
                ready = [n for n in self.names if art.cached(n)]
                if ready:
                    self.i = self.names.index(ready[0])
                    self.img = art.load(ready[0], size)
                    self.img_for = ready[0] if self.img is not None else None
        if self.img is None:
            return super().draw(pen, ctx)
        pen.image(0, 0, 1, 1, self.img)
        kind = self._particle_kind(ctx)
        if kind != "clear" and "nether" not in name:
            self.weather.draw(pen, "#ffffff" if kind == "snow" else "#9fb4d8")
        if "night" in art.MINECRAFT.get(name, "") or "nether" in name:
            self.flies.draw(pen, "#ffb347" if "nether" in name else "#d8ff6a", band=(0.3, 0.95), level=ctx.level())
        now_playing_card(pen, ctx, accent="#55ff77")
        corner_clock(pen, ctx)
