"""Measuring: a ruler you stretch between two fingertips, and a cutting-mat
style grid with centimetre marks and 30/45/60 degree guides.

Real sizes need the desk's size: PROJECTOR_DESK_W_CM / PROJECTOR_DESK_H_CM in
config.py (or .env), the width and height of the projected area in cm."""
import math

from projector.apps.base import DeskObject, CYAN, ORANGE, WHITE, YELLOW, mix, glow_line

try:
    import config
except Exception:  # pragma: no cover
    config = None


def desk_cm():
    w = float(getattr(config, "PROJECTOR_DESK_W_CM", 0) or 60)
    h = float(getattr(config, "PROJECTOR_DESK_H_CM", 0) or 34)
    return w, h


def length_cm(x1, y1, x2, y2):
    W, H = desk_cm()
    return math.hypot((x2 - x1) * W, (y2 - y1) * H)


class Ruler(DeskObject):
    """Pinch an end to stretch it, pinch the middle to move it, fist to remove."""
    kind = "ruler"
    title = "Ruler"
    color = YELLOW
    default_size = (0.3, 0.05)

    def setup(self, x1=None, y1=None, x2=None, y2=None, **_):
        self.a = [x1 if x1 is not None else self.x, y1 if y1 is not None else self.y + self.h / 2]
        self.b = [x2 if x2 is not None else self.x + self.w, y2 if y2 is not None else self.y + self.h / 2]
        self._fit()

    def _fit(self):
        self.x, self.y = min(self.a[0], self.b[0]), min(self.a[1], self.b[1])
        self.w, self.h = max(abs(self.a[0] - self.b[0]), 0.001), max(abs(self.a[1] - self.b[1]), 0.001)

    def _seg_dist(self, x, y):
        (x1, y1), (x2, y2) = self.a, self.b
        dx, dy = x2 - x1, y2 - y1
        L = dx * dx + dy * dy
        t = 0 if L == 0 else min(max(((x - x1) * dx + (y - y1) * dy) / L, 0), 1)
        return math.hypot(x - (x1 + t * dx), y - (y1 + t * dy))

    def hit_test(self, x, y):
        return self._seg_dist(x, y) < 0.03

    def cm(self):
        return length_cm(self.a[0], self.a[1], self.b[0], self.b[1])

    def angle(self):
        W, H = desk_cm()
        return math.degrees(math.atan2(-(self.b[1] - self.a[1]) * H, (self.b[0] - self.a[0]) * W)) % 180

    def on_event(self, ev):
        k, x, y, hand = ev.kind, ev.x, ev.y, getattr(ev, "hand_id", 0)
        if k == "fist":
            self.remove_me()
            return True
        if k == "pinch_start":
            da = math.hypot(x - self.a[0], y - self.a[1])
            db = math.hypot(x - self.b[0], y - self.b[1])
            mode = "a" if da < 0.035 and da <= db else ("b" if db < 0.035 else "move")
            self._grab[hand] = {"mode": mode, "px": x, "py": y}
            return True
        if k in ("pinch_move", "pinch_end") and hand in self._grab:
            g = self._grab[hand]
            if g["mode"] in ("a", "b"):
                p = self.a if g["mode"] == "a" else self.b
                p[0], p[1] = min(max(x, 0), 1), min(max(y, 0), 1)
            else:
                dx, dy = x - g["px"], y - g["py"]
                for p in (self.a, self.b):
                    p[0] += dx
                    p[1] += dy
                g["px"], g["py"] = x, y
            self._fit()
            if k == "pinch_end":
                self._grab.pop(hand, None)
            return True
        return k == "tap"

    def draw(self, c):
        (x1, y1), (x2, y2) = self.a, self.b
        glow_line(c, x1, y1, x2, y2, self.color, width=3)
        W, H = desk_cm()
        total = self.cm()
        if total > 0:
            asp = getattr(c, "aspect", 16 / 9.0)
            ux, uy = (x2 - x1) / total, (y2 - y1) / total            # one cm along the ruler, desk units
            px_, py_ = -(y2 - y1), (x2 - x1) * asp                    # perpendicular in square screen space
            n = math.hypot(px_, py_) or 1
            nx, ny = px_ / n * 0.02 / asp, py_ / n * 0.02
            for i in range(int(total) + 1):
                f = 1.0 if i % 10 == 0 else (0.7 if i % 5 == 0 else 0.4)
                px, py = x1 + ux * i, y1 + uy * i
                c.line(px, py, px + nx * f, py + ny * f, color=self.color, width=1)
        for p in (self.a, self.b):
            c.circle(p[0], p[1], 0.012, color=WHITE if self._grab else self.color, width=2)
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        c.text(mx, my - 0.03, "%.1f cm   %.0f°" % (total, self.angle()), size=0.026, color=WHITE, bold=True)

    def state(self):
        return {"a": list(self.a), "b": list(self.b)}

    def load_state(self, s):
        self.a = list(s.get("a", self.a))
        self.b = list(s.get("b", self.b))
        self._fit()

    def apply_dict(self, d):
        self.load_state(d.get("state") or {})

    def label(self):
        return "a ruler reading %.1f centimetres" % self.cm()


class Grid(DeskObject):
    """Cutting-mat grid: 1 cm lines, bold every 5 and 10, numbered edges,
    and 30/45/60 degree guides from the bottom-left corner."""
    kind = "grid"
    title = "Grid"
    color = CYAN
    default_size = (1.0, 1.0)

    def setup(self, angles=True, **_):
        self.angles = bool(angles)

    def on_tap(self, lx, ly):
        self.angles = not self.angles
        return True

    def draw(self, c):
        if self._grab or self._hover:
            DeskObject.draw(self, c)
            return
        self.draw_content(c, self.x, self.y, self.w, self.h)

    def draw_content(self, c, x, y, w, h):
        W, H = desk_cm()
        cw, ch = w * W, h * H     # cm covered
        faint, mid, bold = mix(self.color, f=0.85), mix(self.color, f=0.65), mix(self.color, f=0.35)
        for i in range(int(cw) + 1):
            px = x + i / W
            col = bold if i % 10 == 0 else (mid if i % 5 == 0 else faint)
            c.line(px, y, px, y + h, color=col, width=2 if i % 10 == 0 else 1)
            if i % 5 == 0:
                c.text(px, y + h - 0.012, str(i), size=0.016, color=mid)
        for j in range(int(ch) + 1):
            py = y + h - j / H
            col = bold if j % 10 == 0 else (mid if j % 5 == 0 else faint)
            c.line(x, py, x + w, py, color=col, width=2 if j % 10 == 0 else 1)
            if j % 5 == 0 and j:
                c.text(x + 0.01, py, str(j), size=0.016, color=mid)
        if self.angles:
            ox, oy = x, y + h
            for deg in (30, 45, 60):
                a = math.radians(deg)
                L = max(cw, ch)
                ex, ey = ox + math.cos(a) * L / W, oy - math.sin(a) * L / H
                c.line(ox, oy, min(ex, x + w), max(ey, y), color=mix(ORANGE, f=0.55), width=1)
                c.text(ox + math.cos(a) * 12 / W, oy - math.sin(a) * 12 / H, "%d°" % deg, size=0.016, color=mix(ORANGE, f=0.3))

    def state(self):
        return {"angles": self.angles}

    def load_state(self, s):
        self.angles = bool(s.get("angles", True))
