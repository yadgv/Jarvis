"""Drawing pad: pinch and move a fingertip to draw. Shape mode turns each
stroke into a clean shape (sketch to shape). Tap the colour strip to change
pen, tap 'shapes' to toggle snapping, make a fist over it to clear."""
from projector.apps import shapes
from projector.apps.base import DeskObject, CYAN, GREEN, ORANGE, RED, WHITE, YELLOW, PURPLE, mix

PENS = [CYAN, WHITE, ORANGE, GREEN, YELLOW, PURPLE, RED]
STRIP = 0.12   # bottom strip (local height) for pens and buttons


class DrawPad(DeskObject):
    kind = "draw"
    title = "Sketch"
    color = CYAN
    default_size = (0.34, 0.4)
    captures_body = True

    def setup(self, snap=False, **_):
        self.strokes = []          # {"pts": [(lx, ly)], "color": c, "shape": name}
        self.pen = CYAN
        self.snap = bool(snap)
        self._live = None

    def _aspect(self):
        _, _, w, h = self.content_rect()
        return (w * 16 / 9.0) / max(h, 1e-6)

    def _strip_tap(self, lx):
        n = len(PENS) + 2
        i = min(int(lx * n), n - 1)
        if i < len(PENS):
            self.pen = PENS[i]
        elif i == len(PENS):
            self.snap = not self.snap
        else:
            self.undo()
        return True

    def on_tap(self, lx, ly):
        if ly >= 1 - STRIP:
            return self._strip_tap(lx)
        return False

    def undo(self):
        if self.strokes:
            self.strokes.pop()

    def on_fist(self):
        self.strokes = []
        return True

    def on_content_pinch(self, phase, lx, ly, ev):
        lx, ly = min(max(lx, 0.0), 1.0), min(max(ly, 0.0), 1.0 - STRIP)
        if phase == "start":
            if ly >= 1 - STRIP - 0.001 and self._live is None:
                return self._strip_tap(lx)
            self._live = {"pts": [(lx, ly)], "color": self.pen, "shape": "free"}
            self.strokes.append(self._live)
        elif self._live is not None:
            last = self._live["pts"][-1]
            if abs(lx - last[0]) + abs(ly - last[1]) > 0.004:
                self._live["pts"].append((lx, ly))
            if phase == "end":
                if self.snap:
                    name, data = shapes.classify(self._live["pts"], self._aspect())
                    if name not in ("free", "dot"):
                        self._live["pts"] = shapes.outline(name, data)
                        self._live["shape"] = name
                self._live = None
        return True

    def shape_names(self):
        return [s["shape"] for s in self.strokes]

    def draw_content(self, c, x, y, w, h):
        dh = h * (1 - STRIP)
        for s in self.strokes:
            pts = [(x + px * w, y + py * h) for px, py in s["pts"]]
            if len(pts) == 1:
                c.circle(pts[0][0], pts[0][1], 0.004, color=s["color"], fill=s["color"])
            elif pts:
                c.polyline(pts, color=mix(s["color"], f=0.7), width=7)
                c.polyline(pts, color=s["color"], width=3)
        # strip
        sy = y + dh
        c.line(x, sy, x + w, sy, color=mix(self.color, f=0.6), width=1)
        n = len(PENS) + 2
        bw = w / n
        for i, col in enumerate(PENS):
            on = col == self.pen
            c.circle(x + bw * (i + 0.5), sy + h * STRIP / 2, h * STRIP * (0.36 if on else 0.26), color=WHITE if on else col,
                     fill=col)
        c.text(x + bw * (len(PENS) + 0.5), sy + h * STRIP / 2, "shapes" if self.snap else "free",
               size=h * STRIP * 0.32, color=GREEN if self.snap else mix(WHITE, f=0.4))
        c.text(x + bw * (len(PENS) + 1.5), sy + h * STRIP / 2, "undo", size=h * STRIP * 0.32, color=mix(WHITE, f=0.3))

    def state(self):
        return {"strokes": [{"pts": [[round(a, 4), round(b, 4)] for a, b in s["pts"]], "color": s["color"],
                             "shape": s["shape"]} for s in self.strokes], "snap": self.snap, "pen": self.pen}

    def load_state(self, s):
        self.strokes = [{"pts": [tuple(p) for p in st.get("pts", [])], "color": st.get("color", CYAN),
                         "shape": st.get("shape", "free")} for st in s.get("strokes", [])]
        self.snap = bool(s.get("snap", False))
        self.pen = s.get("pen", CYAN)

    def label(self):
        return "a sketch pad with %d strokes" % len(self.strokes)
