"""The projector window: borderless, fullscreen on the projector's monitor,
black background (black = no light, so it's invisible on the wall/desk),
redrawn about 30 times a second on its own thread.

Each frame: queued hand events -> scene.dispatch, then mode.update(dt),
scene.update(dt), scene.draw_all(canvas), mode.draw_overlay(canvas).

Canvas draws in normalized 0..1 coordinates with '#rrggbb' colours and
applies the brightness setting itself. RecordingCanvas has the same methods
and just records them (tests, headless).

No projector plugged in: start() opens a small preview window on the main
screen instead (preview=True), so everything can still be tried.
"""
import queue
import sys
import threading
import time

from projector import events

FPS = 30
PREVIEW_SIZE = (960, 540)
SOLE_SCREEN = [False]  # True on the room hub: its only screen (HDMI) is the projector, so go full screen there
FONT = "Segoe UI" if sys.platform == "win32" else "DejaVu Sans"


# ---------- monitors ----------
def monitors() -> list:
    """[(left, top, width, height, is_primary), ...] for every screen. On
    Windows from the system; elsewhere just the one screen tkinter sees."""
    if sys.platform == "win32":
        try:
            return _win_monitors()
        except Exception as e:
            print(f"[projector] couldn't list monitors: {e}")
    if _host["root"] is not None or _own_host():
        return _host_screen()
    try:
        import tkinter as tk
        r = tk.Tk()
        r.withdraw()
        out = [(0, 0, r.winfo_screenwidth(), r.winfo_screenheight(), True)]
        r.destroy()
        return out
    except Exception:
        return []


def _win_monitors():
    import ctypes
    from ctypes import wintypes

    class MONITORINFO(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                    ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]
    found = []
    proc = ctypes.WINFUNCTYPE(ctypes.c_int, wintypes.HMONITOR, wintypes.HDC,
                              ctypes.POINTER(wintypes.RECT), wintypes.LPARAM)

    def cb(hmon, hdc, rect, data):
        info = MONITORINFO()
        info.cbSize = ctypes.sizeof(MONITORINFO)
        ctypes.windll.user32.GetMonitorInfoW(hmon, ctypes.byref(info))
        r = info.rcMonitor
        found.append((r.left, r.top, r.right - r.left, r.bottom - r.top, bool(info.dwFlags & 1)))
        return 1
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)   # real pixels, not scaled ones
    except Exception:
        pass
    ctypes.windll.user32.EnumDisplayMonitors(None, None, proc(cb), 0)
    return found


def pick_monitor(choice=0, found=None):
    """The projector's (left, top, width, height), or None if there's only
    one screen. choice 0 = automatic (the first screen that isn't the main
    one), 1.. = that screen in Windows' order."""
    found = monitors() if found is None else found
    if not found:
        return None
    if SOLE_SCREEN[0] and not choice:
        return found[0][:4]
    if choice and 1 <= int(choice) <= len(found):
        m = found[int(choice) - 1]
        return m[:4]
    others = [m for m in found if not m[4]]
    return others[0][:4] if others else None


def describe_monitors(found=None) -> str:
    found = monitors() if found is None else found
    if not found:
        return "I can't see any screens."
    parts = [f"{i}: {w}x{h}{' (main)' if p else ''}" for i, (l, t, w, h, p) in enumerate(found, 1)]
    return f"{len(found)} screen{'s' if len(found) != 1 else ''}: " + ", ".join(parts) + "."


# ---------- colours ----------
def dim(color, brightness=1.0):
    """'#rrggbb' scaled toward black by brightness (0..1)."""
    if not color or not isinstance(color, str) or not color.startswith("#") or len(color) != 7:
        return color
    if brightness >= 0.999:
        return color
    b = max(0.0, min(1.0, brightness))
    r, g, bl = (int(color[i:i + 2], 16) for i in (1, 3, 5))
    return "#%02x%02x%02x" % (int(r * b), int(g * b), int(bl * b))


# ---------- canvases ----------
class RecordingCanvas:
    """Same drawing methods as Canvas; records (name, kwargs) in .ops."""

    def __init__(self, width=1280, height=720, brightness=1.0):
        self.width, self.height, self.brightness = width, height, brightness
        self.ops = []

    @property
    def aspect(self):
        return self.width / float(self.height or 1)

    def px(self, x, y):
        return x * self.width, y * self.height

    def clear(self):
        self.ops = []

    def _rec(self, name, **kw):
        self.ops.append((name, kw))

    def rect(self, x, y, w, h, color="#ffffff", fill=None, width=2, radius=0):
        self._rec("rect", x=x, y=y, w=w, h=h, color=color, fill=fill, width=width, radius=radius)

    def circle(self, cx, cy, r, color="#ffffff", fill=None, width=2):
        self._rec("circle", cx=cx, cy=cy, r=r, color=color, fill=fill, width=width)

    def line(self, x1, y1, x2, y2, color="#ffffff", width=2):
        self._rec("line", x1=x1, y1=y1, x2=x2, y2=y2, color=color, width=width)

    def polyline(self, points, color="#ffffff", width=2, closed=False, fill=None):
        self._rec("polyline", points=list(points), color=color, width=width, closed=closed, fill=fill)

    def text(self, x, y, s, size=0.04, color="#ffffff", align="center", bold=False):
        self._rec("text", x=x, y=y, s=str(s), size=size, color=color, align=align, bold=bold)

    def image(self, x, y, w, h, src):
        self._rec("image", x=x, y=y, w=w, h=h, src=src)


class Canvas(RecordingCanvas):
    """Draws on a tkinter Canvas (display thread only)."""

    def __init__(self, tk_canvas, width, height, brightness=1.0):
        super().__init__(width, height, brightness)
        self.tk = tk_canvas
        self._images = {}      # (key, w, h, brightness) -> PhotoImage, kept alive
        self._used = set()

    def clear(self):
        self.tk.delete("all")
        for k in [k for k in self._images if k not in self._used]:
            del self._images[k]     # images not drawn last frame
        self._used = set()

    def _c(self, color):
        return dim(color, self.brightness) if color else ""

    def _w(self, width):
        return max(1, int(round(width * max(1.0, self.height / 720.0))))

    def rect(self, x, y, w, h, color="#ffffff", fill=None, width=2, radius=0):
        x1, y1 = self.px(x, y)
        x2, y2 = self.px(x + w, y + h)
        if radius:
            r = min(radius * self.height, abs(x2 - x1) / 2, abs(y2 - y1) / 2)
            pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
                   x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
            self.tk.create_polygon(pts, smooth=True, outline=self._c(color), fill=self._c(fill),
                                   width=self._w(width))
        else:
            self.tk.create_rectangle(x1, y1, x2, y2, outline=self._c(color), fill=self._c(fill),
                                     width=self._w(width))

    def circle(self, cx, cy, r, color="#ffffff", fill=None, width=2):
        x, y = self.px(cx, cy)
        rp = r * self.height
        self.tk.create_oval(x - rp, y - rp, x + rp, y + rp, outline=self._c(color), fill=self._c(fill),
                            width=self._w(width))

    def line(self, x1, y1, x2, y2, color="#ffffff", width=2):
        self.tk.create_line(*self.px(x1, y1), *self.px(x2, y2), fill=self._c(color), width=self._w(width),
                            capstyle="round")

    def polyline(self, points, color="#ffffff", width=2, closed=False, fill=None):
        flat = [v for p in points for v in self.px(p[0], p[1])]
        if len(flat) < 4:
            return
        if closed or fill:
            self.tk.create_polygon(flat, outline=self._c(color), fill=self._c(fill), width=self._w(width))
        else:
            self.tk.create_line(flat, fill=self._c(color), width=self._w(width), joinstyle="round")

    def text(self, x, y, s, size=0.04, color="#ffffff", align="center", bold=False):
        anchor = {"left": "w", "right": "e"}.get(align, "center")
        font = (FONT, -max(6, int(size * self.height)), "bold" if bold else "normal")
        self.tk.create_text(*self.px(x, y), text=str(s), fill=self._c(color), font=font, anchor=anchor,
                            justify={"left": "left", "right": "right"}.get(align, "center"))

    def image(self, x, y, w, h, src):
        pw, ph = max(1, int(w * self.width)), max(1, int(h * self.height))
        key = (src if isinstance(src, str) else id(src), pw, ph, round(self.brightness, 2))
        photo = self._images.get(key)
        if photo is None:
            try:
                from PIL import Image, ImageEnhance, ImageTk
                img = Image.open(src) if isinstance(src, str) else src
                img = img.convert("RGB").resize((pw, ph))
                if self.brightness < 0.999:
                    img = ImageEnhance.Brightness(img).enhance(self.brightness)
                photo = ImageTk.PhotoImage(img, master=self.tk)
            except Exception as e:
                print(f"[projector] image {src!r} failed: {e}")
                return
            self._images[key] = photo
        self._used.add(key)
        self.tk.create_image(*self.px(x, y), image=photo, anchor="nw")


# ---------- the GUI's Tk (one Tk, one thread) ----------
_host = {"root": None, "thread": None}
_calls = queue.Queue()


def attach(root):
    """Call once on the GUI thread with the GUI's Tk root: the projector window
    then lives on that Tk instead of a second Tk on another thread."""
    _host["root"], _host["thread"] = root, threading.current_thread()
    _pump()


def _pump():
    root = _host["root"]
    if root is None:
        return
    while True:
        try:
            fn = _calls.get_nowait()
        except queue.Empty:
            break
        try:
            fn()
        except Exception as e:
            print(f"[projector] window call failed: {e}")
    try:
        root.after(50, _pump)
    except Exception:          # the GUI closed
        _host["root"] = None


def _own_host() -> bool:
    """No GUI (the room hub): one hidden Tk on one thread that lives for the whole run, and the
    projector window is a Toplevel of it. Making and destroying a Tk per "projector on/off" killed
    the hub with "Tcl_AsyncDelete: async handler deleted by the wrong thread" (Tcl's interpreter
    freed on another thread); this root is never destroyed."""
    if _host["root"] is not None:
        return True
    ready, err = threading.Event(), []

    def run():
        try:
            import tkinter as tk
            root = tk.Tk()
            root.withdraw()
        except Exception as e:
            err.append(e)
            ready.set()
            return
        attach(root)
        ready.set()
        while True:  # the root stays even if a mainloop call ends
            try:
                root.mainloop()
            except Exception as e:
                print(f"[projector] window loop: {e}")
            time.sleep(0.2)

    threading.Thread(target=run, daemon=True, name="projector-tk").start()
    ready.wait(5)
    return not err and _host["root"] is not None


def _host_screen() -> list:
    """The one screen's size, asked on the Tk thread ([] if it doesn't answer in 2 s)."""
    if threading.current_thread() is _host["thread"]:
        r = _host["root"]
        return [(0, 0, r.winfo_screenwidth(), r.winfo_screenheight(), True)]
    out, done = [], threading.Event()

    def ask():
        try:
            out.extend(_host_screen())
        finally:
            done.set()
    _calls.put(ask)
    done.wait(2)
    return out


def _on_host(fn):
    """Run fn on the GUI thread (now, if we're already on it)."""
    if threading.current_thread() is _host["thread"]:
        fn()
    else:
        _calls.put(fn)


# ---------- the window ----------
class Display:
    def __init__(self):
        self.scene = None
        self.mode = None
        self.brightness = 1.0
        self.rect = None          # (left, top, w, h) on screen
        self.preview = False
        self.frames = 0
        self.fps = 0.0
        self.last_event = time.time()
        self.hooks = []           # fn(dt) every frame (auto-off etc.)
        self._thread = None
        self._stop = threading.Event()
        self._ready = threading.Event()
        self._error = None
        self._win = None          # the Tk / Toplevel window while open
        self._gen = 0             # bumps every start, so an old window's loop ends itself

    @property
    def running(self):
        if self._stop.is_set() or self._win is None:
            return False
        return self._thread is None or self._thread.is_alive()

    def start(self, rect=None, preview=False) -> bool:
        """Open the window (rect = the projector's monitor; None = preview on
        the main screen). False and .error if tkinter can't open one.

        With the orb GUI running (attach() was called), the window is a
        Toplevel of the GUI's own Tk, built and drawn on the GUI's thread.
        A second Tk() on another thread is what crashed Hikari on
        "projector on" (tkinter/Tcl aren't safe across two interpreters in
        two threads), so the own-thread Tk is only for runs without the GUI."""
        if self.running:
            return True
        self.rect, self.preview, self._error = rect, preview or rect is None, None
        self._stop.clear()
        self._ready.clear()
        self._gen += 1
        gen = self._gen
        if _host["root"] is not None or (sys.platform != "win32" and _own_host()):
            self._thread = None
            _on_host(lambda: self._open_hosted(gen))
        else:
            self._thread = threading.Thread(target=self._run, args=(gen,), daemon=True, name="projector")
            self._thread.start()
        if not self._ready.wait(5) and self._error is None:
            self._error = "the window took too long to open"
        return self._error is None and self.running

    @property
    def error(self):
        return self._error

    def stop(self):
        self._stop.set()
        t = self._thread
        if t and t is not threading.current_thread():
            t.join(2)
        self._thread = None
        if self._win is not None and _host["root"] is not None:
            _on_host(self._close_stale)

    def _close_stale(self):
        """Host thread: close the window now if nothing restarted it meanwhile."""
        if self._stop.is_set() and self._win is not None:
            try:
                self._win.destroy()
            except Exception:
                pass
            self._win = None

    def set_brightness(self, pct):
        self.brightness = max(0.05, min(1.0, float(pct) / 100.0))

    def _run(self, gen):
        """No GUI: our own Tk on our own thread."""
        try:
            import tkinter as tk
            root = tk.Tk()
        except Exception as e:
            self._error = f"no window: {e}"
            self._ready.set()
            return
        if not self._build(root, gen):
            return
        try:
            root.mainloop()
        finally:
            if self._win is root:
                self._win = None

    def _open_hosted(self, gen):
        """GUI thread: a Toplevel of the GUI's Tk."""
        if gen != self._gen or self._stop.is_set():
            self._ready.set()
            return
        if self._win is not None:      # an old window still closing
            try:
                self._win.destroy()
            except Exception:
                pass
            self._win = None
        try:
            import tkinter as tk
            win = tk.Toplevel(_host["root"])
        except Exception as e:
            self._error = f"no window: {e}"
            self._ready.set()
            return
        self._build(win, gen)

    def _build(self, win, gen) -> bool:
        """Set the window up and start its frame loop (on the window's thread)."""
        try:
            import tkinter as tk
            win.title("Hikari projector")
            win.configure(bg="black")
            if self.preview:
                w, h = PREVIEW_SIZE
                win.geometry(f"{w}x{h}+60+60")
            else:
                l, t, w, h = self.rect
                win.overrideredirect(True)
                win.geometry(f"{w}x{h}+{l}+{t}")
                win.attributes("-topmost", True)
                win.config(cursor="none")
            cv = tk.Canvas(win, bg="black", highlightthickness=0, width=w, height=h)
            cv.pack(fill="both", expand=True)
            win.bind("<Escape>", lambda e: self._stop.set())
            win.protocol("WM_DELETE_WINDOW", self._stop.set)
            canvas = Canvas(cv, w, h, self.brightness)
        except Exception as e:
            self._error = f"window setup failed: {e}"
            self._ready.set()
            try:
                win.destroy()
            except Exception:
                pass
            return False
        self._win = win
        self._ready.set()
        last = time.time()
        fps_t, fps_n = last, 0

        def frame():
            nonlocal last, fps_t, fps_n
            if self._stop.is_set() or gen != self._gen:
                try:
                    win.destroy()
                except Exception:
                    pass
                if self._win is win:
                    self._win = None
                return
            now = time.time()
            dt, last = now - last, now
            try:
                canvas.width, canvas.height = max(1, cv.winfo_width()), max(1, cv.winfo_height())
                canvas.brightness = self.brightness
                self.step(canvas, dt)
            except Exception as e:
                print(f"[projector] frame failed: {e}")
            self.frames += 1
            fps_n += 1
            if now - fps_t >= 2:
                self.fps, fps_t, fps_n = fps_n / (now - fps_t), now, 0
            spent = (time.time() - now) * 1000
            win.after(max(1, int(1000 / FPS - spent)), frame)
        win.after(1, frame)
        return True

    def step(self, canvas, dt):
        """One frame (also used by tests with a RecordingCanvas)."""
        for ev in events.drain():
            self.last_event = ev.t
            if self.scene is not None:
                self.scene.dispatch(ev)
        for fn in list(self.hooks):
            try:
                fn(dt)
            except Exception as e:
                print(f"[projector] hook failed: {e}")
        mode, scene = self.mode, self.scene
        if mode is not None:
            mode.update(dt)
        if scene is not None:
            scene.update(dt)
        canvas.clear()
        if scene is not None:
            scene.draw_all(canvas)
        if mode is not None:
            mode.draw_overlay(canvas)


_display = Display()


def get() -> Display:
    return _display


def monitor_rect():
    """The projector window's (left, top, width, height) right now, or None."""
    return _display.rect if _display.running else None
