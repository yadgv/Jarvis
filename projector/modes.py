"""Projector modes: "wall" and "desk" (more can be registered).

    register("wall", WallMode)   or   MODE = WallMode in projector/wall/__init__.py
    start("desk") / stop() / switch("wall") / toggle() / current() / scene()

A mode gets a fresh Scene on start; the display calls mode.update(dt) and
mode.draw_overlay(canvas) every frame. If projector/<name>/ is missing or
broken, a simple built-in placeholder runs instead so the window still works.

The last mode is remembered (memory/projector.json) for "projector on".
Settings (brain/settings.py): projector_monitor (0 = auto), projector_brightness
(%), projector_auto_off (minutes with no hands, no projector command and no
PC input; 0 = never).
"""
import importlib
import threading
import time

from projector import display as _display
from projector.scene import Scene, SceneObject

FILE = "projector.json"
NAMES = {"wall": "Wall mode", "desk": "Desk mode"}

_registry = {}
_lock = threading.RLock()
_state = {"mode": None, "name": None, "scene": None, "active_at": time.time(), "test": None}


class Mode:
    """Base class for a projector mode."""
    name = "mode"
    title = "Mode"

    def start(self, scene):
        self.scene = scene

    def stop(self):
        pass

    def update(self, dt):
        pass

    def draw_overlay(self, canvas):
        pass


# ---------- built-in placeholders (until wall/ and desk/ land) ----------
class _Clock(SceneObject):
    def __init__(self, x, y, size):
        super().__init__(x - 0.2, y - size, 0.4, size * 2, id="clock")
        self.cx, self.cy, self.size = x, y, size

    def draw(self, canvas):
        canvas.text(self.cx, self.cy, time.strftime("%I:%M").lstrip("0"), size=self.size, color="#b44dff")


class WallPlaceholder(Mode):
    name, title = "wall", "Wall mode"

    def start(self, scene):
        super().start(scene)
        scene.add(_Clock(0.5, 0.45, 0.18))

    def draw_overlay(self, canvas):
        canvas.text(0.5, 0.7, "Hikari", size=0.05, color="#6a2a99")


class DeskPlaceholder(Mode):
    name, title = "desk", "Desk mode"

    def start(self, scene):
        super().start(scene)
        scene.add(_Clock(0.5, 0.5, 0.12))

    def draw_overlay(self, canvas):
        # a faint frame shows where the projected area ends (handy for aiming)
        canvas.rect(0.01, 0.01, 0.98, 0.98, color="#3a1a55", width=2, radius=0.03)


_PLACEHOLDERS = {"wall": WallPlaceholder, "desk": DeskPlaceholder}


class TestPattern(SceneObject):
    """Corners, a grid, colour bars and the resolution: for focus, keystone and aiming."""

    def __init__(self):
        super().__init__(0, 0, 1, 1, id="test_pattern")
        self.z = 1000

    def hit_test(self, x, y):
        return False

    def draw(self, canvas):
        for i in range(1, 10):
            canvas.line(i / 10, 0, i / 10, 1, color="#333333", width=1)
            canvas.line(0, i / 10, 1, i / 10, color="#333333", width=1)
        canvas.rect(0.002, 0.003, 0.996, 0.994, color="#ffffff", width=3)
        s = 0.06
        for cx, cy in ((0, 0), (1, 0), (0, 1), (1, 1)):
            x = cx - s if cx else 0
            y = cy - s * canvas.aspect if cy else 0
            canvas.rect(x, y, s, s * canvas.aspect, color="#ffffff", fill="#ffffff", width=1)
        canvas.line(0.45, 0.5, 0.55, 0.5, color="#ffffff", width=2)
        canvas.line(0.5, 0.5 - 0.05 * canvas.aspect, 0.5, 0.5 + 0.05 * canvas.aspect, color="#ffffff", width=2)
        canvas.circle(0.5, 0.5, 0.2, color="#ffffff", width=2)
        bars = ("#ffffff", "#ffff00", "#00ffff", "#00ff00", "#ff00ff", "#ff0000", "#0000ff", "#9400d3")
        for i, c in enumerate(bars):
            canvas.rect(0.2 + i * 0.075, 0.78, 0.075, 0.08, color=c, fill=c, width=1)
        canvas.text(0.5, 0.2, f"{canvas.width} x {canvas.height}", size=0.06, color="#ffffff", bold=True)
        canvas.text(0.5, 0.93, "Hikari projector test", size=0.035, color="#aaaaaa")


# ---------- registry ----------
def register(name, cls):
    """Add or replace a mode class (a Mode subclass)."""
    _registry[name] = cls


def names():
    return sorted(set(_registry) | set(_PLACEHOLDERS))


def _resolve(name):
    if name in _registry:
        return _registry[name]
    try:
        mod = importlib.import_module(f"projector.{name}")
        cls = getattr(mod, "MODE", None)
        if cls is not None:
            _registry[name] = cls
            return cls
    except ImportError as e:
        if f"projector.{name}" not in str(e):
            print(f"[projector] {name} mode failed to load: {e}")
    except Exception as e:
        print(f"[projector] {name} mode failed to load: {e}")
    return _PLACEHOLDERS.get(name)


# ---------- settings + memory ----------
def _setting(key, default):
    try:
        from brain import settings
        return settings.app().get(key, default)
    except Exception:
        return default


def last_mode():
    try:
        from brain import memory
        name = (memory._read(FILE, {}) or {}).get("last_mode")
    except Exception:
        name = None
    return name if name in names() else "wall"


def _remember(name):
    try:
        from brain import memory
        data = memory._read(FILE, {}) or {}
        data["last_mode"] = name
        memory._write(FILE, data)
    except Exception as e:
        print(f"[projector] couldn't save the mode: {e}")


# ---------- start / stop ----------
def current():
    """The running Mode instance, or None."""
    return _state["mode"] if _display.get().running else None


def current_name():
    return _state["name"] if _display.get().running else None


def scene():
    return _state["scene"]


def touch():
    """Something happened (command, hand, input): push back auto-off."""
    _state["active_at"] = time.time()


def _open_display():
    disp = _display.get()
    disp.set_brightness(_setting("projector_brightness", 100))
    if disp.running:
        return disp, ""
    rect = _display.pick_monitor(int(_setting("projector_monitor", 0) or 0))
    if not disp.start(rect):
        return None, disp.error or "the window wouldn't open"
    if _auto_off not in disp.hooks:
        disp.hooks.append(_auto_off)
    note = "" if rect else " I don't see a projector, so it's in a preview window on this screen."
    return disp, note


def start(name=None) -> str:
    """Start a mode (None = the last one). Returns what to say."""
    name = (name or last_mode()).lower().strip()
    cls = _resolve(name)
    if cls is None:
        return f"I don't have a {name} mode, sir. I have: {', '.join(names())}."
    with _lock:
        disp, note = _open_display()
        if disp is None:
            return f"I couldn't open the projector window, sir: {note}."
        _stop_mode(disp)
        sc = Scene()
        try:
            mode = cls()
            mode.start(sc)
        except Exception as e:
            print(f"[projector] {name} mode failed to start: {e}")
            fallback = _PLACEHOLDERS.get(name, WallPlaceholder)
            sc, mode = Scene(), fallback()
            mode.start(sc)
        if _state["test"] is not None:
            sc.add(_state["test"])
        _state.update(mode=mode, name=name, scene=sc)
        disp.scene, disp.mode = sc, mode
        touch()
        _remember(name)
    title = getattr(mode, "title", None) or NAMES.get(name, name.title())
    return f"{title}, sir.{note}"


switch = start


def _stop_mode(disp):
    mode = _state["mode"]
    disp.scene, disp.mode = None, None
    if mode is not None:
        try:
            mode.stop()
        except Exception as e:
            print(f"[projector] {_state['name']} mode failed to stop: {e}")
    _state.update(mode=None, name=None, scene=None)


def stop() -> str:
    disp = _display.get()
    with _lock:
        was = disp.running
        _stop_mode(disp)
        disp.stop()
    return "Projector off, sir." if was else "The projector is already off, sir."


def toggle() -> str:
    return stop() if _display.get().running else start()


def status() -> str:
    disp = _display.get()
    if not disp.running:
        return f"The projector is off, sir. Last mode was {NAMES.get(last_mode(), last_mode())}."
    where = "in a preview window" if disp.preview else "on the projector"
    return (f"{NAMES.get(_state['name'], _state['name'])}, {where}, "
            f"at {int(round(disp.brightness * 100))}% brightness.")


def set_brightness(pct) -> str:
    pct = max(5, min(100, int(pct)))
    _display.get().set_brightness(pct)
    try:
        from brain import settings
        settings.save({"projector_brightness": pct})
    except Exception:
        pass
    touch()
    return f"Projector at {pct}%, sir."


def test_pattern(on=True) -> str:
    """Show (or hide) the test pattern over whatever mode is running."""
    with _lock:
        if not on:
            if _state["scene"] is not None and _state["test"] is not None:
                _state["scene"].remove(_state["test"])
            _state["test"] = None
            return "Test pattern off, sir."
        _state["test"] = TestPattern()
        if not _display.get().running:
            msg = start()
        else:
            msg = ""
            _state["scene"].add(_state["test"])
        touch()
    return ("Test pattern on, sir. " + (msg if "preview" in msg else "")).strip()


# ---------- auto-off ----------
def _pc_idle_seconds():
    try:
        import ctypes
        import sys
        if sys.platform != "win32":
            return None

        class LASTINPUTINFO(ctypes.Structure):
            _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]
        info = LASTINPUTINFO()
        info.cbSize = ctypes.sizeof(info)
        ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info))
        return (ctypes.windll.kernel32.GetTickCount() - info.dwTime) / 1000.0
    except Exception:
        return None


_check = {"at": 0.0}


def idle_seconds(now=None):
    """Seconds since the last hand event, projector command or PC input."""
    now = now or time.time()
    disp = _display.get()
    quiet = now - max(_state["active_at"], disp.last_event)
    pc = _pc_idle_seconds()
    return quiet if pc is None else min(quiet, pc)


def _auto_off(dt):
    now = time.time()
    if now - _check["at"] < 10:
        return
    _check["at"] = now
    minutes = int(_setting("projector_auto_off", 90) or 0)
    if minutes and idle_seconds(now) > minutes * 60:
        print(f"[projector] off after {minutes} min with nothing happening")
        threading.Thread(target=stop, daemon=True).start()
