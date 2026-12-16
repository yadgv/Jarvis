"""Calculator, dice and a coin."""
import ast
import operator
import random

from projector.apps.base import DeskObject, CYAN, GREEN, ORANGE, WHITE, YELLOW, mix

KEYS = [["C", "(", ")", "<"], ["7", "8", "9", "/"], ["4", "5", "6", "*"], ["1", "2", "3", "-"], ["0", ".", "=", "+"]]
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.USub: operator.neg, ast.UAdd: operator.pos, ast.Pow: operator.pow}


def safe_eval(expr):
    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.UnaryOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](ev(n.operand))
        raise ValueError("bad")
    return ev(ast.parse(expr, mode="eval"))


def nice(v):
    if isinstance(v, float) and v.is_integer() and abs(v) < 1e15:
        return str(int(v))
    return ("%.10g" % v) if isinstance(v, float) else str(v)


class Calculator(DeskObject):
    kind = "calculator"
    title = "Calculator"
    color = CYAN
    default_size = (0.18, 0.4)

    def setup(self, **_):
        self.expr = ""
        self.result = ""

    def press(self, key):
        if key == "C":
            self.expr, self.result = "", ""
        elif key == "<":
            self.expr = self.expr[:-1]
        elif key == "=":
            try:
                self.result = nice(safe_eval(self.expr))
                self.expr = self.result
            except Exception:
                self.result = "error"
        else:
            if self.result and self.expr == self.result and key not in "+-*/":
                self.expr = ""
            self.result = ""
            self.expr += key
        return True

    def on_tap(self, lx, ly):
        top = 0.22
        if ly < top:
            return False
        row = min(int((ly - top) / ((1 - top) / 5)), 4)
        col = min(int(lx * 4), 3)
        return self.press(KEYS[row][col])

    def draw_content(self, c, x, y, w, h):
        top = h * 0.22
        c.rect(x + 0.006, y + 0.006, w - 0.012, top - 0.012, color=mix(self.color, f=0.5), width=1, radius=0.005)
        shown = self.result or self.expr or "0"
        c.text(x + w - 0.012, y + top / 2, shown[-14:], size=top * 0.5, color=WHITE, align="right", bold=True)
        kh, kw = (h - top) / 5, w / 4
        for r, row in enumerate(KEYS):
            for i, k in enumerate(row):
                bx, by = x + i * kw, y + top + r * kh
                col = ORANGE if k in "/*-+=" else (YELLOW if k in "C<" else self.color)
                c.rect(bx + kw * 0.08, by + kh * 0.1, kw * 0.84, kh * 0.8, color=col, fill=mix(col, f=0.88), width=2,
                       radius=0.006)
                c.text(bx + kw / 2, by + kh / 2, k, size=kh * 0.42, color=WHITE)

    def state(self):
        return {"expr": self.expr}

    def load_state(self, s):
        self.expr = s.get("expr", "")


PIPS = {1: [(0.5, 0.5)], 2: [(0.25, 0.25), (0.75, 0.75)], 3: [(0.25, 0.25), (0.5, 0.5), (0.75, 0.75)],
        4: [(0.25, 0.25), (0.75, 0.25), (0.25, 0.75), (0.75, 0.75)],
        5: [(0.25, 0.25), (0.75, 0.25), (0.5, 0.5), (0.25, 0.75), (0.75, 0.75)],
        6: [(0.25, 0.25), (0.75, 0.25), (0.25, 0.5), (0.75, 0.5), (0.25, 0.75), (0.75, 0.75)]}
ROLL_SECS = 0.7


class Dice(DeskObject):
    kind = "dice"
    title = "Dice"
    color = GREEN
    default_size = (0.18, 0.16)

    def setup(self, count=2, rng=None, **_):
        self.count = max(1, min(int(count or 2), 6))
        self.rng = rng or random.Random()
        self.values = [self.rng.randint(1, 6) for _ in range(self.count)]
        self.rolled_at = -10.0

    def roll(self):
        self.values = [self.rng.randint(1, 6) for _ in range(self.count)]
        self.rolled_at = self.now()
        return self.values

    def on_tap(self, lx, ly):
        self.roll()
        return True

    def rolling(self):
        return self.now() - self.rolled_at < ROLL_SECS

    def draw_content(self, c, x, y, w, h):
        asp = getattr(c, "aspect", 16 / 9.0)
        n = self.count
        size_h = min(h * 0.62, (w / n) * asp * 0.8)
        size_w = size_h / asp
        gap = (w - n * size_w) / (n + 1)
        show = [self.rng.randint(1, 6) for _ in range(n)] if self.rolling() else self.values
        for i, v in enumerate(show):
            dx = x + gap + i * (size_w + gap)
            dy = y + (h * 0.82 - size_h) / 2
            c.rect(dx, dy, size_w, size_h, color=self.color, fill=mix(self.color, f=0.85), width=2, radius=0.008)
            for px, py in PIPS[v]:
                c.circle(dx + px * size_w, dy + py * size_h, size_h * 0.08, color=WHITE, fill=WHITE)
        c.text(x + w / 2, y + h * 0.9, "rolling..." if self.rolling() else "total %d" % sum(self.values),
               size=h * 0.11, color=self.color)

    def state(self):
        return {"count": self.count, "values": self.values}

    def load_state(self, s):
        self.count = int(s.get("count", self.count))
        self.values = list(s.get("values", self.values))[: self.count] or self.values

    def label(self):
        return "%d dice showing %s" % (self.count, ", ".join(map(str, self.values)))


class Coin(DeskObject):
    kind = "coin"
    title = "Coin"
    color = YELLOW
    default_size = (0.12, 0.18)

    def setup(self, rng=None, **_):
        self.rng = rng or random.Random()
        self.side = "heads"
        self.flipped_at = -10.0

    def flip(self):
        self.side = self.rng.choice(["heads", "tails"])
        self.flipped_at = self.now()
        return self.side

    def on_tap(self, lx, ly):
        self.flip()
        return True

    def draw_content(self, c, x, y, w, h):
        import math
        asp = getattr(c, "aspect", 16 / 9.0)
        r = min(w * asp, h * 0.75) * 0.42
        t = self.now() - self.flipped_at
        squash = abs(math.cos(t * 18)) if t < ROLL_SECS else 1.0
        cx, cy = x + w / 2, y + h * 0.42
        pts = [(cx + math.cos(a) * r / asp, cy + math.sin(a) * r * max(squash, 0.08))
               for a in [2 * math.pi * i / 40 for i in range(41)]]
        c.polyline(pts, color=self.color, width=3, fill=mix(self.color, f=0.8))
        if t >= ROLL_SECS:
            c.text(cx, cy, "H" if self.side == "heads" else "T", size=r * 0.9, color=WHITE, bold=True)
        c.text(cx, y + h * 0.9, self.side if t >= ROLL_SECS else "...", size=h * 0.1, color=self.color)

    def state(self):
        return {"side": self.side}

    def load_state(self, s):
        self.side = s.get("side", "heads")
