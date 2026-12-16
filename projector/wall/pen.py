"""Pen: the one way wall scenes draw.

Wraps the projector core's Canvas (normalized 0..1 coords, '#rrggbb' colours)
and scales every colour by a brightness factor, so "dim the wall", the fade
between scenes and "he left the room" all work the same for every scene.
Pictures are darkened once per brightness step and cached (cheap per frame).
"""


def mix(a, b, t):
    """Colour between a (t=0) and b (t=1), both '#rrggbb'."""
    t = 0.0 if t < 0 else 1.0 if t > 1 else t
    ca = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    cb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(int(x + (y - x) * t) for x, y in zip(ca, cb))


def shade(color, k):
    """Colour scaled towards black: k=1 unchanged, 0 black."""
    return mix("#000000", color, k)


STEPS = 12   # brightness steps for darkened picture copies


class Pen:
    def __init__(self, canvas, k=1.0):
        self.c = canvas
        self.k = k
        self._dark = {}   # (id(img), step) -> darkened copy

    @property
    def aspect(self):
        w, h = getattr(self.c, "width", 16), getattr(self.c, "height", 9)
        return (w / h) if h else 16 / 9

    def _c(self, color):
        return color if self.k >= 0.999 else shade(color, self.k)

    def rect(self, x, y, w, h, fill):
        self.c.rect(x, y, w, h, color=self._c(fill), fill=self._c(fill), width=0)

    def frame(self, x, y, w, h, color, width=2, radius=0):
        self.c.rect(x, y, w, h, color=self._c(color), fill=None, width=width, radius=radius)

    def circle(self, cx, cy, r, fill):
        """r is a fraction of the height (the core's rule)."""
        self.c.circle(cx, cy, r, color=self._c(fill), fill=self._c(fill), width=0)

    def ring(self, cx, cy, r, color, width=2):
        self.c.circle(cx, cy, r, color=self._c(color), fill=None, width=width)

    def line(self, x1, y1, x2, y2, color, width=2):
        self.c.line(x1, y1, x2, y2, color=self._c(color), width=width)

    def poly(self, points, fill):
        self.c.polyline(points, color=self._c(fill), width=0, closed=True, fill=self._c(fill))

    def path(self, points, color, width=2):
        self.c.polyline(points, color=self._c(color), width=width)

    def text(self, x, y, s, size=0.04, color="#ffffff", align="center", bold=False):
        self.c.text(x, y, s, size=size, color=self._c(color), align=align, bold=bold)

    def image(self, x, y, w, h, img):
        if img is None:
            return
        if self.k < 0.999 and hasattr(img, "point"):
            step = max(0, int(self.k * STEPS))
            key = (id(img), step)
            if key not in self._dark:
                if len(self._dark) > 64:
                    self._dark.clear()
                f = step / STEPS
                self._dark[key] = img.point(lambda v: int(v * f))
            img = self._dark[key]
        self.c.image(x, y, w, h, img)
