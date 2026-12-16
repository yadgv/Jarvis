"""DeskObject: the base every desk app builds on.

Gives each object a glowing frame, a title bar (pinch it to drag), an x in the
corner (tap or pinch it to remove), a resize handle (pinch the bottom-right
corner and pull), and two-hand pinch to scale. Apps fill in draw_content,
on_tap, on_content_pinch, state/load_state.

Coordinates are normalized 0..1 desk (projector) space. "Local" coords passed
to apps are 0..1 inside the content area (below the title bar).
"""
import math
import time

from projector.apps._compat import SceneObject

CYAN = "#39d5ff"
ICE = "#bff3ff"
ORANGE = "#ff6a3d"
WHITE = "#e8fbff"
GREEN = "#5dffa8"
RED = "#ff4d6d"
YELLOW = "#ffd84d"
PURPLE = "#b08cff"
BG = "#04121a"

HANDLE = 0.028       # resize handle / close button size
MIN_W, MIN_H = 0.06, 0.06


def mix(color, other="#000000", f=0.5):
    """Blend two '#rrggbb' colours; f=0 gives color, f=1 gives other."""
    a = [int(color[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(other[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(int(round(p + (q - p) * f)) for p, q in zip(a, b))


def glow_rect(canvas, x, y, w, h, color, radius=0.0, width=2, fill=None):
    canvas.rect(x, y, w, h, color=mix(color, f=0.75), fill=fill, width=width + 6, radius=radius)
    canvas.rect(x, y, w, h, color=color, width=width, radius=radius)


def glow_line(canvas, x1, y1, x2, y2, color, width=2):
    canvas.line(x1, y1, x2, y2, color=mix(color, f=0.75), width=width + 5)
    canvas.line(x1, y1, x2, y2, color=color, width=width)


def glow_poly(canvas, pts, color, width=2, closed=False):
    if len(pts) < 2:
        return
    canvas.polyline(pts, color=mix(color, f=0.75), width=width + 5, closed=closed)
    canvas.polyline(pts, color=color, width=width, closed=closed)


class DeskObject(SceneObject):
    kind = "object"
    title = "Object"
    color = CYAN
    default_size = (0.2, 0.2)
    captures_body = False   # True: pinching the body goes to the app (draw, spin) instead of dragging
    keep_square = False     # resize keeps w:h
    scale_from_content = False  # a second hand pinching while the body is held scales (3D models)

    def __init__(self, x=None, y=None, w=None, h=None, id=None, clock=None, **opts):
        dw, dh = self.default_size
        w = dw if w is None else w
        h = dh if h is None else h
        x = (0.5 - w / 2) if x is None else x
        y = (0.5 - h / 2) if y is None else y
        try:
            SceneObject.__init__(self, x=x, y=y, w=w, h=h, id=id)
        except TypeError:  # pragma: no cover - older core signature
            SceneObject.__init__(self)
            self.x, self.y, self.w, self.h = x, y, w, h
            if id:
                self.id = id
        if not getattr(self, "id", None):
            self.id = "%s%d" % (self.kind, int(time.time() * 1000) % 100000)
        if not hasattr(self, "visible"):
            self.visible = True
        if not hasattr(self, "z"):
            self.z = 0
        self.clock = clock or time.time
        self.desk = None          # set by the Desk; used to remove ourselves
        self.removed = False
        self._grab = {}           # hand_id -> {"mode", "ox", "oy", ...}
        self._two = None          # two-hand scale start
        self._hover = False
        self.setup(**opts)

    # ---- for apps -------------------------------------------------------
    def setup(self, **opts):
        pass

    def draw_content(self, canvas, x, y, w, h):
        pass

    def on_tap(self, lx, ly):
        return False

    def on_content_pinch(self, phase, lx, ly, ev):
        """phase is 'start', 'move' or 'end'. Only called when captures_body."""
        return False

    def on_fist(self):
        return False

    def state(self):
        return {}

    def load_state(self, s):
        pass

    def label(self):
        """Short words for 'what's on my desk'."""
        return self.title.lower()

    def now(self):
        return self.clock()

    # ---- geometry -------------------------------------------------------
    def bar_h(self):
        return min(0.04, self.h * 0.22)

    def content_rect(self):
        b = self.bar_h()
        return self.x, self.y + b, self.w, self.h - b

    def to_local(self, x, y):
        cx, cy, cw, ch = self.content_rect()
        return (x - cx) / max(cw, 1e-6), (y - cy) / max(ch, 1e-6)

    def in_close(self, x, y):
        return self.x + self.w - HANDLE * 1.4 <= x <= self.x + self.w and self.y <= y <= self.y + self.bar_h()

    def in_handle(self, x, y):
        return self.x + self.w - HANDLE <= x <= self.x + self.w + HANDLE * 0.3 and \
            self.y + self.h - HANDLE <= y <= self.y + self.h + HANDLE * 0.3

    def in_bar(self, x, y):
        return self.x <= x <= self.x + self.w and self.y <= y <= self.y + self.bar_h()

    def hit_test(self, x, y):
        pad = HANDLE * 0.3
        return self.x - pad <= x <= self.x + self.w + pad and self.y - pad <= y <= self.y + self.h + pad

    def move_to(self, x, y):
        self.x = min(max(x, 0.0), 1.0 - self.w)
        self.y = min(max(y, 0.0), 1.0 - self.h)

    def resize(self, w, h):
        w = min(max(w, MIN_W), 1.0)
        h = min(max(h, MIN_H), 1.0)
        if self.keep_square:
            s = max(w / self.default_size[0], h / self.default_size[1])
            w, h = self.default_size[0] * s, self.default_size[1] * s
        self.w, self.h = min(w, 1.0 - self.x), min(h, 1.0 - self.y)

    # ---- events ---------------------------------------------------------
    def remove_me(self):
        self.removed = True
        if self.desk is not None:
            self.desk.remove(self)

    def on_event(self, ev):
        k, x, y, hand = ev.kind, ev.x, ev.y, getattr(ev, "hand_id", 0)
        if k == "hand_move":
            self._hover = self.hit_test(x, y)
            return False
        if k == "tap":
            if self.in_close(x, y):
                self.remove_me()
                return True
            if self.in_bar(x, y):
                return True
            lx, ly = self.to_local(x, y)
            return bool(self.on_tap(lx, ly)) or True
        if k == "fist":
            return bool(self.on_fist())
        if k == "open_palm":
            return False
        if k == "pinch_start":
            others = [h for h in self._grab if h != hand]
            if others and (self._grab[others[0]]["mode"] in ("drag", "resize") or
                           (self._grab[others[0]]["mode"] == "content" and self.scale_from_content)):
                o = self._grab[others[0]]
                self._two = {"d": max(math.hypot(x - o["lx"], y - o["ly"]), 1e-3), "w": self.w, "h": self.h,
                             "cx": self.x + self.w / 2, "cy": self.y + self.h / 2, "other": others[0]}
                self._grab[hand] = {"mode": "scale", "lx": x, "ly": y}
                return True
            if self.in_close(x, y):
                mode = "close"
            elif self.in_handle(x, y):
                mode = "resize"
            elif self.in_bar(x, y) or not self.captures_body:
                mode = "drag"
            else:
                mode = "content"
            self._grab[hand] = {"mode": mode, "ox": x - self.x, "oy": y - self.y, "lx": x, "ly": y,
                                "w": self.w, "h": self.h, "sx": x, "sy": y}
            if mode == "content":
                lx, ly = self.to_local(x, y)
                self.on_content_pinch("start", lx, ly, ev)
            self.z = getattr(self, "z", 0)
            return True
        if k in ("pinch_move", "pinch_end"):
            g = self._grab.get(hand)
            if g is None:
                return False
            g["lx"], g["ly"] = x, y
            if self._two and len(self._grab) >= 2:
                a, b = list(self._grab.values())[:2]
                d = math.hypot(a["lx"] - b["lx"], a["ly"] - b["ly"])
                f = d / self._two["d"]
                self.resize(self._two["w"] * f, self._two["h"] * f)
                self.move_to(self._two["cx"] - self.w / 2, self._two["cy"] - self.h / 2)
            elif g["mode"] == "drag":
                self.move_to(x - g["ox"], y - g["oy"])
            elif g["mode"] == "resize":
                self.resize(g["w"] + (x - g["sx"]), g["h"] + (y - g["sy"]))
            elif g["mode"] == "content":
                lx, ly = self.to_local(x, y)
                self.on_content_pinch("move" if k == "pinch_move" else "end", lx, ly, ev)
            if k == "pinch_end":
                if g["mode"] == "close" and self.in_close(x, y):
                    self._grab.pop(hand, None)
                    self.remove_me()
                    return True
                self._grab.pop(hand, None)
                if self._two:
                    self._two = None
                    for v in self._grab.values():   # the hand still pinching drags from here
                        v.update(mode="drag", ox=v["lx"] - self.x, oy=v["ly"] - self.y)
            return True
        return False

    # ---- drawing --------------------------------------------------------
    def draw(self, canvas):
        if not getattr(self, "visible", True):
            return
        c = self.color
        held = bool(self._grab)
        edge = WHITE if held else c
        glow_rect(canvas, self.x, self.y, self.w, self.h, edge, radius=0.01, fill=BG)
        b = self.bar_h()
        canvas.line(self.x, self.y + b, self.x + self.w, self.y + b, color=mix(c, f=0.5), width=1)
        canvas.text(self.x + 0.01, self.y + b / 2, self.title, size=b * 0.55, color=c, align="left", bold=True)
        # close x
        cx, cy, s = self.x + self.w - HANDLE * 0.8, self.y + b / 2, b * 0.22
        sx = s / getattr(canvas, "aspect", 16 / 9.0)
        canvas.line(cx - sx, cy - s, cx + sx, cy + s, color=mix(c, f=0.3), width=2)
        canvas.line(cx - sx, cy + s, cx + sx, cy - s, color=mix(c, f=0.3), width=2)
        # resize corner
        hx, hy = self.x + self.w, self.y + self.h
        canvas.line(hx - HANDLE, hy - 0.004, hx - 0.004, hy - HANDLE, color=mix(c, f=0.3), width=2)
        canvas.line(hx - HANDLE * 0.55, hy - 0.004, hx - 0.004, hy - HANDLE * 0.55, color=mix(c, f=0.3), width=2)
        cx, cy, cw, ch = self.content_rect()
        self.draw_content(canvas, cx, cy, cw, ch)

    # ---- saving ---------------------------------------------------------
    def to_dict(self):
        return {"kind": self.kind, "id": self.id, "x": round(self.x, 4), "y": round(self.y, 4),
                "w": round(self.w, 4), "h": round(self.h, 4), "state": self.state()}

    def apply_dict(self, d):
        for k in ("x", "y", "w", "h"):
            if k in d:
                setattr(self, k, float(d[k]))
        self.load_state(d.get("state") or {})


def buttons_row(canvas, x, y, w, h, labels, color=CYAN, active=None):
    """Draw a row of equal buttons; returns nothing. Pair with button_at."""
    n = len(labels)
    bw = w / n
    for i, lab in enumerate(labels):
        bx = x + i * bw + bw * 0.08
        on = active is not None and active == i
        canvas.rect(bx, y, bw * 0.84, h, color=WHITE if on else color, fill=mix(color, f=0.85), width=2, radius=0.006)
        canvas.text(bx + bw * 0.42, y + h / 2, lab, size=h * 0.5, color=WHITE if on else color)


def button_at(lx, n):
    """Which of n equal-width buttons a local x falls in."""
    return min(max(int(lx * n), 0), n - 1)
