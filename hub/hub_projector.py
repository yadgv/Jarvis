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
TOOLS = ("projector_mode", "projector_brightness", "projector_test", "projector_screens", "desk_control")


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


class HubProjector:
    def __init__(self, eye, folder, log=print, say=None, pc_token=None):
        self.eye, self.folder, self.log, self.say = eye, folder, log, say
        self.pc_token = pc_token or (lambda: "")
        self.tracker, self.skills, self.error = None, None, ""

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
            display.FPS = 20  # the Nano also runs the camera, GPU vision and hearing; 30 fps Tk starved them
            self.tracker = DeskTracker(self.folder, source=EyeSource(self.eye), finder=EyeHands(self.eye),
                                       log=self.log)
            want_hands(self.eye, lambda: bool(self.tracker and self.tracker.running))
            modes.register("desk", lambda: DeskMode(tracker=self.tracker, say=self.say))
            proj, desk = _load("projector"), _load("desk")
            runs = {s["name"]: s["run"] for s in proj.SKILLS + desk.SKILLS}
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

    # ---- voice ----
    def handle(self, text):
        """A projector/desk sentence said to the hub -> the reply, else None."""
        t = _NAME.sub("", (text or "").strip())
        if not t or not re.search(r"projector|desk|wall|table|test pattern|calibrat|cursor|pointer|nudge|"
                                  r"hand tracking|see my hands", t, re.I):
            return None
        if not self._ready():
            if re.search(r"projector|desk mode|wall mode", t, re.I):
                return "The projector can't start on the hub ({}).".format(self.error)
            return None
        proj_parse, desk_parse, _ = self.skills
        hit = proj_parse(t) or desk_parse(t)
        return self.run(hit[0], hit[1]) if hit else None

    # ---- PC Hikari (POST /projector, its pairing token) ----
    def from_pc(self, token, body):
        mine = self.pc_token() or ""
        if not (mine and token and hmac.compare_digest(str(token), str(mine))):
            return None
        return {"reply": self.run(str(body.get("tool") or ""), body.get("args") or {})}
