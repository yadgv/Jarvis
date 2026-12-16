"""Desk mode (projector pointed down at the desk, camera looking down too): Hikari sees his hands.

  hands.py      hand finders (MediaPipe, OpenCV fallback), smoothing, steady ids
  calibrate.py  camera -> projector homography from projected dots, manual nudge, saved in memory/
  gestures.py   hands -> Events (hover, pinch drag, dwell tap, fist, open palm, two-hand zoom/rotate)
  tracker.py    DeskTracker: start/stop/subscribe, camera thread, posts to projector.events
  fake.py       recorded/synthetic hands for tests (no camera needed)
DeskMode below plugs into the projector core (projector.modes.Mode): it runs the tracker, draws the
fingertip cursors, the tap ring and the calibration dots. The core imports MODE lazily on "desk mode".
"""
import threading
import time

try:
    from projector.modes import Mode as _Base
except Exception:  # core not installed yet
    class _Base:
        name, title = "", ""

        def start(self, scene):
            pass

        def stop(self):
            pass

        def update(self, dt):
            pass

        def draw_overlay(self, canvas):
            pass

_ACTIVE = [None]
CURSOR = "#8b5cf6"      # violet (theme)
PINCH = "#f0abfc"
DOT = "#ffffff"


def active():
    """The running DeskMode, or None."""
    return _ACTIVE[0]


def _call(canvas, name, *a, **kw):
    fn = getattr(canvas, name, None)
    if fn is None:
        return
    try:
        fn(*a, **kw)
    except TypeError:
        kw.pop("width", None)
        kw.pop("fill", None)
        try:
            fn(*a, **kw)
        except Exception:
            pass
    except Exception:
        pass


class DeskMode(_Base):
    name = "desk"
    title = "Desk mode"

    def __init__(self, tracker=None, say=None, *a, **kw):
        try:
            super().__init__(*a, **kw)
        except TypeError:
            super().__init__()
        self.tracker, self.say, self.scene = tracker, say, None
        self.cursors = {}  # hand id -> (x, y, pinching, dwell, seen)
        self.off = None
        self.lock, self.touched = threading.Lock(), 0.0
        self.message, self.message_until = "", 0.0

    def _tracker(self):
        if self.tracker is None:
            from projector.desk.tracker import DeskTracker
            self.tracker = DeskTracker()
        return self.tracker

    def start(self, scene=None):
        self.scene = scene
        tr = self._tracker()
        self.off = tr.subscribe(self._event)
        tr.start()
        _ACTIVE[0] = self
        if tr.finder is None:
            from projector.desk.hands import INSTALL_HINT
            self.note("No hand tracking yet: " + INSTALL_HINT, 30)
        elif not tr.cal.done:
            self.calibrate()

    def stop(self):
        if self.off:
            self.off()
            self.off = None
        if self.tracker is not None:
            self.tracker.stop()
        if _ACTIVE[0] is self:
            _ACTIVE[0] = None
        self.cursors.clear()

    def calibrate(self, done=None):
        def finished(ok, msg):
            self.note(msg)
            say = self.say
            if say is None:
                try:
                    from skills.camera import _say as say
                except Exception:
                    say = None
            if say:
                try:
                    say(msg)
                except Exception:
                    pass
            if done:
                done(ok, msg)
        self.note("Calibrating: keep your hands off the desk")
        return self._tracker().calibrate(finished)

    def note(self, text, seconds=4.0):
        self.message, self.message_until = text, time.monotonic() + seconds

    def _event(self, e):
        """Tracker thread: keep the newest cursor per hand (drawn on the display thread)."""
        now = time.monotonic()
        with self.lock:
            if e.kind == "hand_move":
                d = e.data or {}
                self.cursors[e.hand_id] = (e.x, e.y, bool(d.get("pinching")), float(d.get("dwell") or 0), now)
            elif e.kind == "pinch_end":
                self.cursors.pop(e.hand_id, None)
        if now - self.touched > 1.0:  # hands on the desk keep the projector from auto-off
            self.touched = now
            try:
                from projector import modes
                modes.touch()
            except Exception:
                pass

    def update(self, dt):
        now = time.monotonic()
        with self.lock:
            for k in [k for k, c in self.cursors.items() if now - c[4] > 0.3]:
                del self.cursors[k]

    def draw_overlay(self, canvas):
        cal = self.tracker.calibrator if self.tracker else None
        if cal is not None and cal.active:
            _call(canvas, "rect", 0, 0, 1, 1, "#000000", fill="#000000", width=0)
            for x, y, r in cal.dots():  # r is a share of the height, like Canvas.circle
                _call(canvas, "circle", x, y, r, DOT, fill=DOT, width=0)
            return
        with self.lock:
            cursors = list(self.cursors.values())
        for x, y, pinching, dwell, _ in cursors:
            color = PINCH if pinching else CURSOR
            _call(canvas, "circle", x, y, 0.012 if pinching else 0.018, color, fill=color if pinching else None,
                  width=3)
            if dwell > 0.05:  # tap ring closes in as the dwell fills
                _call(canvas, "circle", x, y, 0.018 + 0.03 * (1 - dwell), CURSOR, width=2)
        if self.message and time.monotonic() < self.message_until:
            _call(canvas, "text", 0.5, 0.06, self.message, size=0.035, color="#e9d5ff")


MODE = DeskMode
