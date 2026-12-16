"""Ambient wall scenes: starfield, aurora, galaxy, fireplace, rain on a window, lofi room.

All dark backgrounds (black is invisible on a projector) and cheap enough for 30 fps.
Most react a little to the music level.
"""
import math

from projector.wall.base import Particles, WallScene, corner_clock, now_playing_card
from projector.wall.pen import mix


class Starfield(WallScene):
    name = "starfield"
    title = "Starfield"
    words = ("stars", "space", "warp")

    def __init__(self, seed=21):
        super().__init__(seed)
        self.s = [self._star() for _ in range(110)]

    def _star(self):
        r = self.rng
        return [r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(0.1, 1.0)]

    def update(self, dt, ctx):
        super().update(dt, ctx)
        speed = 0.12 + 0.5 * ctx.level()
        for st in self.s:
            st[2] -= dt * speed
            if st[2] <= 0.02:
                st[:] = self._star()
                st[2] = 1.0

    def draw(self, pen, ctx):
        pen.rect(0, 0, 1, 1, "#000000")
        for x, y, z in self.s:
            sx, sy = 0.5 + x / z * 0.25, 0.5 + y / z * 0.25 * pen.aspect / 1.78
            z2 = z + 0.04
            px, py = 0.5 + x / z2 * 0.25, 0.5 + y / z2 * 0.25 * pen.aspect / 1.78
            if 0 <= sx <= 1 and 0 <= sy <= 1:
                pen.line(px, py, sx, sy, mix("#000000", "#cfe0ff", 1 - z), max(1, int(3 * (1 - z))))
        now_playing_card(pen, ctx, accent="#7aa2ff")


class Aurora(WallScene):
    name = "aurora"
    title = "Aurora"
    words = ("northern lights",)

    def __init__(self, seed=22):
        super().__init__(seed)
        self.stars = [(self.rng.random(), self.rng.random() * 0.7) for _ in range(60)]

    def draw(self, pen, ctx):
        pen.rect(0, 0, 1, 1, "#02040a")
        for x, y in self.stars:
            pen.rect(x, y, 0.0015, 0.0015 * pen.aspect, "#8090a0")
        lvl = ctx.level()
        for band, (col, base, amp) in enumerate((("#1aff8c", 0.32, 0.07), ("#22d3c5", 0.40, 0.05),
                                                 ("#8a4dff", 0.26, 0.04))):
            for layer in range(4):             # stacked ribbons fake a soft glow
                pts = []
                for i in range(41):
                    x = i / 40
                    y = (base + layer * 0.025 + amp * math.sin(x * 5 + self.t * (0.25 + band * 0.1))
                         + 0.02 * math.sin(x * 13 - self.t * 0.6 + band))
                    pts.append((x, y))
                pen.path(pts, mix("#02040a", col, (0.55 - layer * 0.12) * (0.8 + 0.4 * lvl)), 10 - layer * 2)
        pen.poly([(0, 0.85)] + [(i / 20, 0.85 - 0.04 * abs(math.sin(i * 1.7))) for i in range(21)]
                 + [(1, 1), (0, 1)], "#000000")      # tree-line silhouette
        corner_clock(pen, ctx, "#9fb0c0")
        now_playing_card(pen, ctx, accent="#1aff8c")


class Galaxy(WallScene):
    name = "galaxy"
    title = "Galaxy"
    words = ("spiral", "milky way")

    def __init__(self, seed=23):
        super().__init__(seed)
        r = self.rng
        self.p = []
        for _ in range(170):
            arm = r.randrange(3)
            d = r.random() ** 0.7
            self.p.append((d, arm * 2.094 + d * 5.5 + r.gauss(0, 0.25), r.random()))

    def draw(self, pen, ctx):
        pen.rect(0, 0, 1, 1, "#000000")
        spin = self.t * 0.04
        lvl = ctx.level()
        pen.circle(0.5, 0.5, 0.05 + 0.01 * lvl, "#3a2a50")
        pen.circle(0.5, 0.5, 0.025 + 0.01 * lvl, "#f5e6ff")
        for d, ang, c in self.p:
            a = ang + spin * (1.6 - d)
            x = 0.5 + math.cos(a) * d * 0.42 / pen.aspect * 1.78 * 0.56
            y = 0.5 + math.sin(a) * d * 0.42 * 0.6
            col = mix("#ffd9a8", "#7f8cff", d) if c > 0.2 else "#ffffff"
            pen.rect(x, y, 0.002 + 0.002 * (1 - d), (0.002 + 0.002 * (1 - d)) * pen.aspect, mix("#000000", col, 1 - d * 0.5))
        now_playing_card(pen, ctx, accent="#b48cff")


class Fireplace(WallScene):
    name = "fireplace"
    title = "Fireplace"
    words = ("fire", "cozy fire")

    def __init__(self, seed=24):
        super().__init__(seed)
        self.flames = [[self.rng.uniform(0.38, 0.62), self.rng.random(), self.rng.uniform(0.6, 1.4)] for _ in range(45)]
        self.embers = Particles("embers", 25, self.rng)

    def update(self, dt, ctx):
        super().update(dt, ctx)
        boost = ctx.level()
        for f in self.flames:
            f[1] += dt * (0.7 + 0.6 * boost) * f[2]
            if f[1] > 1:
                f[0], f[1] = self.rng.uniform(0.38, 0.62), 0.0
        self.embers.update(dt, boost=boost)

    def draw(self, pen, ctx):
        pen.rect(0, 0, 1, 1, "#050302")
        for row in range(6):                       # brick surround
            for col in range(10):
                x = col * 0.1 + (0.05 if row % 2 else 0)
                pen.rect(x + 0.003, 0.4 + row * 0.1, 0.094, 0.094, "#1d0f0a")
        pen.rect(0.3, 0.45, 0.4, 0.5, "#000000")    # the hearth opening
        glow = 0.6 + 0.3 * math.sin(self.t * 3) * 0.3 + 0.3 * ctx.level()
        pen.circle(0.5, 0.88, 0.12, mix("#000000", "#5a1a00", glow))
        for x, life, s in self.flames:
            y = 0.9 - life * 0.38
            r = 0.035 * (1 - life) * s
            if r > 0.003:
                col = mix("#fff3b0", "#ff5a00", life) if life < 0.6 else mix("#ff5a00", "#3a0a00", (life - 0.6) / 0.4)
                pen.circle(x + 0.03 * math.sin(self.t * 4 + s * 5) * life, y, r, col)
        pen.rect(0.36, 0.9, 0.28, 0.035, "#3a2414")  # logs
        pen.rect(0.4, 0.88, 0.22, 0.03, "#4a2e1a")
        self.embers.draw(pen, "#ffb347", band=(0.45, 0.95))
        now_playing_card(pen, ctx, accent="#ff8a3d")


class RainWindow(WallScene):
    name = "rain"
    title = "Rain on the window"
    words = ("rainy window", "rain on window", "rainy")

    def __init__(self, seed=25):
        super().__init__(seed)
        r = self.rng
        self.bokeh = [(r.random(), 0.3 + r.random() * 0.6, r.uniform(0.02, 0.06),
                       r.choice(("#ffb35c", "#ff6b6b", "#7ad7ff", "#ffe08a")), r.random()) for _ in range(22)]
        self.rain = Particles("rain", 90, r)
        self.drops = [[r.random(), r.random(), r.uniform(0.02, 0.08)] for _ in range(26)]

    def update(self, dt, ctx):
        super().update(dt, ctx)
        self.rain.update(dt, wind=-0.3)
        for d in self.drops:                       # drops sliding down the glass
            d[1] += dt * d[2] * (1 if self.rng.random() > 0.3 else 0)
            if d[1] > 1.02:
                d[0], d[1] = self.rng.random(), -0.02

    def draw(self, pen, ctx):
        pen.rect(0, 0, 1, 1, "#04060c")
        for x, y, r, col, ph in self.bokeh:        # blurry city lights
            k = 0.18 + 0.08 * math.sin(self.t * 0.4 + ph * 6)
            pen.circle(x, y, r, mix("#04060c", col, k))
            pen.circle(x, y, r * 0.6, mix("#04060c", col, k * 1.6))
        self.rain.draw(pen, "#2a3550")
        for x, y, _ in self.drops:
            pen.circle(x, y, 0.006, "#5a6a88")
            pen.line(x, y - 0.03, x, y, "#2d3850", 2)
        pen.rect(0, 0.49, 1, 0.012, "#000000")      # window frame cross
        pen.rect(0.495, 0, 0.012, 1, "#000000")
        corner_clock(pen, ctx, "#8090a8")
        now_playing_card(pen, ctx, accent="#7ad7ff")


class Lofi(WallScene):
    name = "lofi"
    title = "Lofi room"
    words = ("lo-fi", "lofi room", "study room", "chill")

    def __init__(self, seed=26):
        super().__init__(seed)
        r = self.rng
        self.city = [(0.08 + i * 0.035, r.uniform(0.18, 0.32), r.random()) for i in range(12)]
        self.rain = Particles("rain", 40, r)

    def update(self, dt, ctx):
        super().update(dt, ctx)
        self.rain.update(dt, wind=-0.2)

    def draw(self, pen, ctx):
        pen.rect(0, 0, 1, 1, "#0c0a14")                     # wall
        pen.rect(0.06, 0.1, 0.44, 0.45, "#141a33")          # window: night city
        for x, top, ph in self.city:
            pen.rect(x, 0.1 + top, 0.03, 0.45 - top, "#0a0d1c")
            for j in range(5):
                if math.sin(ph * 40 + j * 3 + int(self.t / 7)) > 0.3:
                    pen.rect(x + 0.008, 0.12 + top + j * 0.04, 0.01, 0.015, "#ffcf6b")
        self.rain.draw(pen, "#3a4670", band=(0.1, 0.55))
        pen.frame(0.06, 0.1, 0.44, 0.45, "#2a2238", 10)
        pen.rect(0.275, 0.1, 0.008, 0.45, "#2a2238")
        pen.rect(0.0, 0.7, 1, 0.3, "#1c1424")                # desk
        pen.rect(0.0, 0.69, 1, 0.015, "#2c2034")
        lamp = 0.6 + 0.1 * math.sin(self.t * 0.5) + 0.25 * ctx.level()
        pen.circle(0.78, 0.6, 0.22, mix("#0c0a14", "#3a2a1a", lamp))   # warm lamp glow
        pen.circle(0.78, 0.6, 0.12, mix("#0c0a14", "#5a3f22", lamp))
        pen.poly([(0.74, 0.5), (0.82, 0.5), (0.85, 0.58), (0.71, 0.58)], "#d9a35b")
        pen.rect(0.775, 0.58, 0.01, 0.11, "#2a2030")
        pen.rect(0.6, 0.63, 0.05, 0.06, "#6b4a7a")           # mug + steam
        for i in range(3):
            y = 0.6 - ((self.t * 0.03 + i * 0.03) % 0.09)
            pen.line(0.615 + i * 0.01, y, 0.62 + i * 0.01 + 0.005 * math.sin(self.t * 2 + i), y - 0.02, "#4a4458", 2)
        pen.rect(0.88, 0.55, 0.05, 0.14, "#2d6b45")          # plant
        pen.rect(0.885, 0.64, 0.04, 0.05, "#5a3a2a")
        pen.rect(0.25, 0.62, 0.22, 0.07, "#1b1b22")          # laptop
        pen.rect(0.27, 0.5, 0.18, 0.12, "#252536")
        pen.rect(0.28, 0.51, 0.16, 0.1, mix("#252536", "#7ad7ff", 0.25 + 0.1 * math.sin(self.t)))
        now_playing_card(pen, ctx, x=0.04, y=0.8, accent="#ffb3d9")
        corner_clock(pen, ctx, "#b0a0c0")
