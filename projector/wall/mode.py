"""WallMode: the projector's wall mode. Picks the scene, fades between scenes,
dims on request or when ziad leaves the room, and remembers the last scene.

The projector core (projector/display.py) calls update(dt) and draw_overlay(canvas)
about 30 times a second. Voice commands reach this through skills/projector_wall.py.
"""
import difflib
import json
import os

from projector.wall import ambient, info, minecraft
from projector.wall.context import Context
from projector.wall.pen import Pen

try:
    from projector.modes import Mode
except ImportError:   # core not there (tests, or before it's installed)
    class Mode:
        name, title = "mode", "Mode"

        def start(self, scene=None):
            pass

        def stop(self):
            pass

        def update(self, dt):
            pass

        def draw_overlay(self, canvas):
            pass

SCENES = [minecraft.MinecraftArt, minecraft.MinecraftWorld, ambient.Lofi, ambient.Aurora, ambient.Fireplace,
          ambient.RainWindow, ambient.Starfield, ambient.Galaxy, info.Clock, info.Weather, info.Calendar,
          info.Lyrics, info.Slideshow, info.Pomodoro]
CYCLE = [s.name for s in SCENES if s.name not in ("pomodoro", "photos", "calendar", "weather", "lyrics")]
FADE = 0.5            # seconds out + in when the scene changes
AWAY_DIM = 0.2        # brightness while nobody's in the room
DIM_MIN = 0.1
TOAST = 3.0           # seconds the scene's name shows after a change
STATE = "wall.json"


def find(name):
    """Scene class for a spoken name ('minecraft', 'northern lights', 'fire'), or None."""
    said = (name or "").lower().strip()
    if not said:
        return None
    for cls in SCENES:
        if said in (cls.name, cls.title.lower()) or said in cls.words:
            return cls
    for cls in SCENES:     # "minecraft music" -> minecraft art, "the fireplace one" -> fireplace
        for w in (cls.name, cls.title.lower()) + tuple(cls.words):
            if w in said:
                return cls
    names = {w: cls for cls in SCENES for w in (cls.name, cls.title.lower()) + tuple(cls.words)}
    close = difflib.get_close_matches(said, list(names), n=1, cutoff=0.75)
    return names[close[0]] if close else None


def _state_path():
    try:
        import config
        base = getattr(config, "MEMORY_DIR", "memory")
    except ImportError:
        base = "memory"
    return os.path.join(base, STATE)


def load_state():
    try:
        with open(_state_path(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_state(**kw):
    st = load_state()
    st.update(kw)
    try:
        os.makedirs(os.path.dirname(_state_path()) or ".", exist_ok=True)
        with open(_state_path(), "w", encoding="utf-8") as f:
            json.dump(st, f)
    except OSError as e:
        print(f"[wall] can't save state: {e}")


class WallMode(Mode):
    name = "wall"
    title = "Wall mode"

    def __init__(self, live=True):
        try:
            super().__init__()
        except TypeError:
            pass
        self.live = live
        st = load_state() if live else {}
        self.ctx = None
        self.scenes = {}
        self.current = None
        self.pending = None           # scene waiting for the fade-out to finish
        self.fade = 1.0               # 0..1, multiplies brightness during a change
        self.fading = 0               # -1 fading out, +1 fading in, 0 steady
        self.user = float(st.get("brightness", 1.0))
        self.away = 1.0
        self.toast = ("", 0.0)
        self.first = st.get("scene") or "minecraft"
        self.video = None             # WallVideo while the wall plays the YouTube loop (video.py)

    def _start_video(self):
        if not self.live:
            return False
        try:
            from projector.wall.video import WallVideo
            v = WallVideo()
        except Exception as e:
            print(f"[wall] video: {e}")
            return False
        if not v.enabled():
            return False
        self.video = v
        return v.start()

    def _stop_video(self):
        v, self.video = self.video, None
        if v is not None:
            v.stop()

    # ---------- core hooks ----------
    def start(self, scene=None):
        if self.ctx is None:
            self.ctx = Context(live=self.live)
        self._show(self.first, fade=False)  # drawn under the video; shows by itself if the video fails
        self._start_video()

    def stop(self):
        self._stop_video()
        if self.current:
            self.current.leave(self.ctx)
        if self.ctx:
            self.ctx.stop()
            self.ctx = None

    def video_on(self):
        """The YouTube loop is on screen: the scenes stop drawing (saves the hub's CPU and power)."""
        v = self.video
        return v is not None and not v.failed and v.state == "playing"

    def update(self, dt):
        if self.ctx is None:
            self.start()
        if self.video_on():
            return
        dt = min(dt, 0.1)
        self.ctx.tick(dt)
        if self.fading:
            self.fade += self.fading * dt / (FADE / 2)
            if self.fade <= 0 and self.pending:
                self.fade, self.fading = 0.0, 1
                self._swap(self.pending)
                self.pending = None
            elif self.fade >= 1:
                self.fade, self.fading = 1.0, 0
        target = 1.0 if self.ctx.present else AWAY_DIM
        self.away += (target - self.away) * min(1.0, dt * (0.3 if target < self.away else 2.0))
        if self.current:
            self.current.update(dt, self.ctx)
        if self.toast[1] > 0:
            self.toast = (self.toast[0], self.toast[1] - dt)

    def draw_overlay(self, canvas):
        if self.ctx is None or self.current is None or self.video_on():
            return
        k = max(0.0, min(1.0, self.user * self.away * self.fade))
        pen = getattr(self, "_pen", None)
        if pen is None or pen.c is not canvas:
            pen = self._pen = Pen(canvas, k)
        pen.k = k
        self.current.draw(pen, self.ctx)
        if self.toast[1] > 0:
            pen.k = max(k, 0.5)
            pen.text(0.5, 0.94, self.toast[0], size=0.035, color="#c8c8d8")

    # ---------- commands (from skills/projector_wall.py) ----------
    def _get(self, cls):
        if cls.name not in self.scenes:
            self.scenes[cls.name] = cls()
        return self.scenes[cls.name]

    def _swap(self, cls):
        if self.current:
            self.current.leave(self.ctx)
        self.current = self._get(cls)
        self.current.enter(self.ctx)
        self.toast = (self.current.title, TOAST)
        if self.live:
            save_state(scene=cls.name)

    def _show(self, name, fade=True):
        cls = find(name) or SCENES[0]
        if not fade or self.current is None:
            self._swap(cls)
            self.fade, self.fading = 1.0, 0
        else:
            self.pending, self.fading = cls, -1
        return cls

    def play_video(self):
        """'play the wall video': back to the YouTube loop. True if it's starting."""
        self._stop_video()
        return self._start_video()

    def set_scene(self, name):
        cls = find(name)
        if cls is None:
            return None
        self._stop_video()  # asking for a scene means he wants the scene, not the video
        self._show(cls.name)
        return cls.title

    def next_scene(self, step=1):
        self._stop_video()
        cur = self.current.name if self.current else CYCLE[0]
        i = CYCLE.index(cur) if cur in CYCLE else -1
        name = CYCLE[(i + step) % len(CYCLE)]
        self._show(name)
        return find(name).title

    def set_brightness(self, value=None, delta=None):
        if value is not None:
            self.user = value
        elif delta is not None:
            self.user += delta
        self.user = max(DIM_MIN, min(1.0, self.user))
        if self.live:
            save_state(brightness=round(self.user, 2))
        return int(round(self.user * 100))

    def scene_command(self, text):
        scene = self.current if self.fading >= 0 else (self._get(self.pending) if self.pending else self.current)
        return scene.command(text, self.ctx) if scene else None

    def music_hint(self, title, artist=""):
        if self.ctx is None:
            self.ctx = Context(live=self.live)
        self.ctx.hint_track = {"title": title, "artist": artist} if title else {}

    def scene_name(self):
        if self.video is not None and not self.video.failed:
            return "the wall video"
        target = self.pending or (type(self.current) if self.current else None)
        return target.title if target else ""


def names():
    """Every scene's spoken name, for the skill description."""
    return [c.name for c in SCENES]
