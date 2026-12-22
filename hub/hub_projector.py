"""The projector on the room hub: the projector (HDMI) and the webcam both plug into the Nano.

Same projector code as the PC (projector/: wall + desk modes, scene, display), run here:
  - the window goes full screen on the hub's only screen (display.SOLE_SCREEN), on the desktop
    session's X display (DISPLAY=:0; XAUTHORITY found by itself). Needs python3.8-tk (install_nano.sh).
  - desk mode tracks hands from the hub camera.Eye's frames and GPU hand points (projector/desk/eye.py),
    so the webcam is opened once; without the GPU model it falls back to the OpenCV skin finder.
  - calibration is saved in ~/.jarvis-hub (desk_calibration.json).
Voice (said to the hub, no model): the PC's own sentences, from skills/projector.py and skills/desk.py
("desk mode", "wall mode", "projector off", "projector test", "dim the projector", "calibrate the desk",
"move the cursor left a bit", "is hand tracking working?").
PC Hikari with PROJECTOR_ON_HUB = True sends its projector/desk tools here (POST /projector).
Python 3.8, stdlib only (tkinter, numpy and cv2 come with the hub's camera setup).
"""
import glob
import hmac
import importlib.util
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_NAME = re.compile(r"^(?:(?:hey|ok|okay)\s+)?(?:hikari|nour)\b[\s,.!]*", re.I)
TOOLS = ("projector_mode", "projector_brightness", "projector_test", "projector_screens", "desk_control", "wall_scene")


def _load(name):
    """skills/<name>.py on its own (skills/__init__.py pulls in every PC skill)."""
    spec = importlib.util.spec_from_file_location("hub_skill_" + name, os.path.join(ROOT, "skills", name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def find_display(env=None, uid=None, home=None):
    """Point tkinter at the desktop session (the hub runs as a service with no DISPLAY). The display name."""
    env = os.environ if env is None else env
    env.setdefault("DISPLAY", ":0")
    if not env.get("XAUTHORITY"):
        uid = getattr(os, "getuid", lambda: 0)() if uid is None else uid
        home = os.path.expanduser("~") if home is None else home
        for path in ["/run/user/{}/gdm/Xauthority".format(uid), os.path.join(home, ".Xauthority")] + \
                sorted(glob.glob("/tmp/xauth*")):
            if os.path.exists(path):
                env["XAUTHORITY"] = path
                break
    return env["DISPLAY"]


_AWAKE = [False]
NO_BLANK = [["xset", "s", "off"], ["xset", "s", "noblank"], ["xset", "-dpms"]]
GNOME_AWAKE = [("org.gnome.desktop.session", "idle-delay", "0"),
               ("org.gnome.desktop.screensaver", "lock-enabled", "false"),
               ("org.gnome.desktop.screensaver", "idle-activation-enabled", "false"),
               ("org.gnome.settings-daemon.plugins.power", "idle-dim", "false"),
               ("org.gnome.settings-daemon.plugins.power", "sleep-inactive-ac-type", "'nothing'")]


def screen_awake_once(run=None, env=None):
    """Turn off X screen blanking + DPMS and the desktop's idle blank/lock. True if xset worked."""
    import subprocess
    run = run or subprocess.run
    env = dict(os.environ if env is None else env)
    find_display(env)
    ok = True
    for cmd in NO_BLANK:
        try:
            ok = run(cmd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5).returncode == 0 and ok
        except Exception:
            ok = False
    uid = getattr(os, "getuid", lambda: 0)()
    bus = "/run/user/{}/bus".format(uid)
    if os.path.exists(bus):
        env.setdefault("DBUS_SESSION_BUS_ADDRESS", "unix:path=" + bus)
    for schema, key, value in GNOME_AWAKE:  # no GNOME/gsettings: ignored
        try:
            run(["gsettings", "set", schema, key, value], env=env, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, timeout=5)
        except Exception:
            pass
    return ok


def keep_screen_on(log=print, every=600):
    """The hub's HDMI screen is the projector: keep it from blanking after a while with no mouse/keyboard.
    Done now and every 10 min (the desktop can switch it back after a re-login). HUB_SCREEN_BLANK=1 skips
    it; HUB_PRESENCE_MONITOR=1 (screen off when he leaves) also skips it."""
    if _AWAKE[0] or os.getenv("HUB_SCREEN_BLANK") == "1" or os.getenv("HUB_PRESENCE_MONITOR") == "1" \
            or not os.path.exists("/tmp/.X11-unix/X0"):  # no desktop screen (tests, a headless board)
        return False
    _AWAKE[0] = True
    import threading
    import time

    def loop():
        said = False
        while True:
            try:
                ok = screen_awake_once()
            except Exception:
                ok = False
            if not said:
                log("projector screen: blanking off" if ok else "projector screen: xset failed (no desktop logged in?)")
                said = ok
            time.sleep(every)
    threading.Thread(target=loop, daemon=True, name="screen-awake").start()
    return True


class HubProjector:
    def __init__(self, eye, folder, log=print, say=None, pc_token=None):
        self.eye, self.folder, self.log, self.say = eye, folder, log, say
        self.pc_token = pc_token or (lambda: "")
        self.tracker, self.skills, self.error = None, None, ""
        self.wall_parse = lambda t, on: None

    # ---- setup (first use) ----
    def _ready(self):
        if self.skills is not None:
            return True
        try:
            os.environ["HIKARI_HUB_SIDE"] = "1"  # skills/projector.py runs here, never sends back to the hub
            find_display()
            from projector import display, modes
            from projector.desk import DeskMode
            from projector.desk.eye import EyeHands, EyeSource, want_hands
            from projector.desk.tracker import DeskTracker
            display.SOLE_SCREEN[0] = True
            keep_screen_on(self.log)
            display.FPS = 20  # the Nano also runs the camera, GPU vision and hearing; 30 fps Tk starved them
            self.tracker = DeskTracker(self.folder, source=EyeSource(self.eye), finder=EyeHands(self.eye),
                                       log=self.log)
            want_hands(self.eye, lambda: bool(self.tracker and self.tracker.running))
            modes.register("desk", lambda: DeskMode(tracker=self.tracker, say=self.say))
            proj, desk, wall = _load("projector"), _load("desk"), _load("projector_wall")
            runs = {s["name"]: s["run"] for s in proj.SKILLS + desk.SKILLS + wall.SKILLS}
            self.wall_parse = wall.parse
            self.skills = (proj.parse, desk.parse, runs)
            return True
        except Exception as e:
            self.error = "{}: {}".format(type(e).__name__, e)
            self.log("projector: can't start on the hub: " + self.error)
            return False

    # ---- one tool ----
    def run(self, tool, args):
        if tool not in TOOLS:
            return "I don't know the projector tool {}, sir.".format(tool)
        if not self._ready():
            return "The projector can't start on the hub ({}).".format(self.error)
        args = dict(args or {})
        if tool == "projector_mode" and args.get("mode") in ("desk", "table") and self.eye is not None:
            if not self.eye.is_on():  # desk mode needs the camera
                self.eye.turn(True)
            self.eye.start()
        reply = self.skills[2][tool](args)
        self.log("projector: {} {} -> {}".format(tool, args, reply))
        return reply

    def _on_wall(self):
        """Wall mode is showing now ("change the scene" is about it, not the light scenes)."""
        if self.skills is None:
            return False
        try:
            from projector import display, modes
            return bool(display.get().running and getattr(modes.current(), "name", "") == "wall")
        except Exception:
            return False

    # ---- voice ----
    def handle(self, text):
        """A projector/desk sentence said to the hub -> the reply, else None."""
        t = _NAME.sub("", (text or "").strip())
        if not t or not re.search(r"projector|desk|wall|table|test pattern|calibrat|cursor|pointer|nudge|"
                                  r"hand tracking|see my hands", t, re.I) and not self._on_wall():
            return None
        if not self._ready():
            if re.search(r"projector|desk mode|wall mode", t, re.I):
                return "The projector can't start on the hub ({}).".format(self.error)
            return None
        proj_parse, desk_parse, _ = self.skills
        hit = proj_parse(t) or desk_parse(t) or self.wall_parse(t, self._on_wall())
        return self.run(hit[0], hit[1]) if hit else None

    # ---- PC Hikari (POST /projector, its pairing token) ----
    def from_pc(self, token, body):
        mine = self.pc_token() or ""
        if not (mine and token and hmac.compare_digest(str(token), str(mine))):
            return None
        return {"reply": self.run(str(body.get("tool") or ""), body.get("args") or {})}
