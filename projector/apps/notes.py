"""Sticky notes, to-do lists and big glowing labels."""
import textwrap

from projector.apps.base import DeskObject, CYAN, GREEN, ORANGE, WHITE, YELLOW, PURPLE, mix

STICKY_COLORS = {"yellow": YELLOW, "orange": ORANGE, "green": GREEN, "blue": CYAN, "purple": PURPLE, "pink": "#ff7ad9"}


def wrap(text, width_chars):
    return textwrap.wrap(text, max(int(width_chars), 4)) or [""]


class StickyNote(DeskObject):
    kind = "sticky"
    title = "Note"
    color = YELLOW
    default_size = (0.16, 0.16)

    def setup(self, text="", color=None, **_):
        self.text = text or "New note"
        if color:
            self.color = STICKY_COLORS.get(str(color).lower(), color if str(color).startswith("#") else YELLOW)

    def draw_content(self, c, x, y, w, h):
        size = min(0.032, h / 5.5)
        chars = w / (size * 0.55) * (9 / 16.0) * 1.7
        lines = wrap(self.text, chars)
        while len(lines) * size * 1.25 > h * 0.9 and size > 0.012:
            size *= 0.88
            lines = wrap(self.text, w / (size * 0.55) * (9 / 16.0) * 1.7)
        for i, ln in enumerate(lines):
            ty = y + size * 0.9 + i * size * 1.25
            if ty > y + h:
                break
            c.text(x + 0.01, ty, ln, size=size, color=WHITE, align="left")

    def state(self):
        return {"text": self.text, "color": self.color}

    def load_state(self, s):
        self.text = s.get("text", self.text)
        self.color = s.get("color", self.color)

    def label(self):
        return "a note saying %s" % self.text


class TodoList(DeskObject):
    """Tap an item to tick it; ticked items fade and sink."""
    kind = "todo"
    title = "To do"
    color = GREEN
    default_size = (0.2, 0.26)

    def setup(self, items=None, text="", **_):
        self.items = []
        for it in (items or []):
            self.add(it)
        for part in [p.strip() for p in (text or "").replace(" and ", ",").split(",") if p.strip()]:
            self.add(part)

    def add(self, text):
        self.items.append({"text": str(text), "done": False})

    def _rows(self):
        return sorted(range(len(self.items)), key=lambda i: self.items[i]["done"])

    def row_h(self, h):
        return min(0.04, h / max(len(self.items), 1))

    def on_tap(self, lx, ly):
        if not self.items:
            return False
        _, _, _, h = self.content_rect()
        rh = self.row_h(h) / h
        idx = int(ly / rh)
        order = self._rows()
        if 0 <= idx < len(order):
            it = self.items[order[idx]]
            it["done"] = not it["done"]
            return True
        return False

    def on_fist(self):
        """A fist on the list clears the ticked items."""
        before = len(self.items)
        self.items = [i for i in self.items if not i["done"]]
        return len(self.items) != before

    def draw_content(self, c, x, y, w, h):
        if not self.items:
            c.text(x + w / 2, y + h / 2, "Say 'add ... to my desk list'", size=min(0.02, h / 6), color=mix(GREEN, f=0.4))
            return
        rh = self.row_h(h)
        for n, i in enumerate(self._rows()):
            it = self.items[i]
            ry = y + n * rh + rh / 2
            if ry > y + h:
                break
            col = mix(GREEN, f=0.6) if it["done"] else GREEN
            box = rh * 0.45
            c.rect(x + 0.01, ry - box / 2, box * 9 / 16.0, box, color=col, width=2, fill=col if it["done"] else None)
            c.text(x + 0.03, ry, it["text"], size=rh * 0.5, color=mix(WHITE, f=0.55) if it["done"] else WHITE, align="left")
            if it["done"]:
                c.line(x + 0.03, ry, x + 0.03 + min(len(it["text"]) * rh * 0.27, w - 0.04), ry, color=col, width=2)

    def state(self):
        return {"items": self.items}

    def load_state(self, s):
        self.items = [dict(text=i.get("text", ""), done=bool(i.get("done"))) for i in s.get("items", [])]

    def label(self):
        left = sum(1 for i in self.items if not i["done"])
        return "a to-do list with %d left" % left


class Label(DeskObject):
    """Big glowing title text, like 'Project Mark 3' across the mat."""
    kind = "label"
    title = "Label"
    color = WHITE
    default_size = (0.4, 0.1)

    def setup(self, text="", **_):
        self.text = text or "Project"

    def draw(self, c):
        if self._grab or self._hover:
            DeskObject.draw(self, c)
            return
        size = min(self.h * 0.7, self.w / max(len(self.text), 1) * 1.9 * 16 / 9.0 * 0.5)
        c.text(self.x + 0.003, self.y + self.h / 2 + 0.004, self.text, size=size, color=mix(CYAN, f=0.6), align="left", bold=True)
        c.text(self.x, self.y + self.h / 2, self.text, size=size, color=WHITE, align="left", bold=True)

    def draw_content(self, c, x, y, w, h):
        c.text(x + 0.005, y + h / 2, self.text, size=min(h * 0.7, 0.06), color=WHITE, align="left", bold=True)

    def state(self):
        return {"text": self.text}

    def load_state(self, s):
        self.text = s.get("text", self.text)

    def label(self):
        return "a label saying %s" % self.text
