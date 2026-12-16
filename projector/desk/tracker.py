"""Desk hand tracker: camera frames -> hands -> projector space -> gesture Events -> subscribers.

    t = DeskTracker(folder)          # memory folder (calibration, hand model)
    off = t.subscribe(callback)      # callback(Event), called on the tracker thread; off() unsubscribes
    t.start(); ...; t.stop()
Every event also goes to the projector core (projector.events.post) when it's installed.
t.calibrate() starts "calibrate the desk"; while it runs, frames go to the Calibrator and the desk
mode draws its dots (t.calibrator.dots()).

Camera: the desk camera (DESK_CAMERA_INDEX in config/.env, default CAMERA_INDEX) is opened here at full
speed with camera.open_device. While the tracker runs, the room camera loop (skills/camera.py's Eye)
lets go of the webcam (Windows lets one app hold it; its paused() hook is wrapped), and gets it back on stop().
Tests: pass source= (anything with read() -> (ok, frame)) and finder= (detect(frame, t) -> [Hand]).
"""
import threading
import time

from projector.desk import events as dev
from projector.desk.calibrate import Calibration, Calibrator
from projector.desk.gestures import Gestures
from projector.desk.hands import Tracks, best_finder

OWNS_CAMERA = [False]  # True while desk tracking holds the webcam


def _hold_room_camera():
    """Make the room camera loop (skills/camera.py's Eye) let go of the webcam while OWNS_CAMERA is set,
    by wrapping its paused() hook at runtime (that file isn't changed)."""
    try:
        from skills import camera as sc
        e = sc.eye()
    except Exception:
        return
    if getattr(e, "_desk_wrapped", False):
        return
    orig = e.paused

    def paused():
        return OWNS_CAMERA[0] or bool(orig and orig())
    e.paused, e._desk_wrapped = paused, True


class CameraSource:
    """The desk webcam, opened with the shared camera.py opener. read() -> (ok, frame)."""

    def __init__(self, index=None, log=print, wait=6.0):
        self.index, self.log, self.wait, self.cap, self.closed = index, log, wait, None, False

    def open(self):
        import camera as cam
        import config
        if cam.cv2 is None:
            self.last = "OpenCV isn't installed"
            return False
        idx = self.index
        if idx is None:
            idx = getattr(config, "DESK_CAMERA_INDEX", None)
            if idx in (None, ""):
                idx = getattr(config, "CAMERA_INDEX", 0)
        end = time.monotonic() + self.wait  # the room camera loop needs a moment to let go
        while self.cap is None and time.monotonic() < end and not self.closed:
            try:
                self.cap = cam.open_device(int(idx) if str(idx).isdigit() else idx)
            except Exception as e:
                self.log("[desk] camera: {}".format(e))
            if self.cap is None:
                time.sleep(0.5)
        if self.cap is not None:
            try:  # small frames are faster to track; 30 fps
                self.cap.set(3, 960)
                self.cap.set(4, 540)
                self.cap.set(5, 30)
            except Exception:
                pass
        return self.cap is not None

    def read(self):
        if self.closed:
            return False, None
        if self.cap is None and not self.open():
            return False, None
        return self.cap.read()

    def close(self):
        self.closed = True
        cap, self.cap = self.cap, None
        if cap is not None:
            try:
                cap.release()
            except Exception:
                pass


class DeskTracker:
    def __init__(self, folder=None, source=None, finder=None, calibration=None, clock=time.monotonic,
                 log=print, post_to_core=True):
        if folder is None:
            import config
            folder = config.MEMORY_DIR
        self.folder, self.log, self.clock = folder, log, clock
        self.source, self.finder = source, finder
        self.cal = calibration or Calibration(folder)
        self.tracks, self.gestures = Tracks(), Gestures()
        self.subs, self.sub_lock = [], threading.Lock()
        self.post_to_core = post_to_core
        self.calibrator, self.on_calibrated = None, None
        self.thread, self.running = None, False
        self.hands, self.fps, self.frames, self.last_error = [], 0.0, 0, ""
        self.frame = None

    # ---- subscribers
    def subscribe(self, callback):
        with self.sub_lock:
            self.subs.append(callback)

        def off():
            with self.sub_lock:
                if callback in self.subs:
                    self.subs.remove(callback)
        return off

    def _emit(self, events):
        with self.sub_lock:
            subs = list(self.subs)
        for e in events:
            for cb in subs:
                try:
                    cb(e)
                except Exception as ex:
                    self.log("[desk] subscriber failed: {}".format(ex))
            if self.post_to_core:
                try:
                    dev.post(e)
                except Exception as ex:
                    self.log("[desk] core post failed: {}".format(ex))

    # ---- one frame
    def process(self, frame, t=None):
        """Track one frame; returns the Events it made (also sent to subscribers)."""
        t = self.clock() if t is None else t
        self.frame, self.frames = frame, self.frames + 1
        if self.calibrator is not None and self.calibrator.active:
            self.calibrator.feed(frame, t)
            if not self.calibrator.active:
                self._calibrated()
            return []
        if self.finder is None:
            return []
        hands = self.finder.detect(frame, t)
        return self.feed_hands(hands, t)

    def feed_hands(self, hands, t):
        """Hands in camera space -> projector space -> Events (the fake-camera harness enters here)."""
        hands = [h.mapped(self.cal) for h in hands]
        hands = self.tracks.update(hands, t)
        self.hands = hands
        ev = self.gestures.update(hands, t)
        self._emit(ev)
        return ev

    # ---- calibration
    def calibrate(self, done=None):
        """Start 'calibrate the desk'. done(ok, message) is called when it ends."""
        cv2 = None
        try:
            import cv2  # noqa: F811
        except Exception:
            pass
        self.calibrator, self.on_calibrated = Calibrator(self.cal, cv2, self.clock), done
        return self.calibrator

    def _calibrated(self):
        ok, msg = self.calibrator.result or (False, "Calibration stopped.")
        self.log("[desk] calibration: {} ({})".format(msg, self.cal.error))
        cb, self.on_calibrated = self.on_calibrated, None
        if cb:
            try:
                cb(ok, msg)
            except Exception as e:
                self.log("[desk] calibration callback failed: {}".format(e))

    # ---- thread
    def start(self):
        if self.running:
            return True
        if self.finder is None:
            self.finder = best_finder(self.folder, log=self.log)
        if self.source is None:
            OWNS_CAMERA[0] = True
            _hold_room_camera()
            self.source = CameraSource(log=self.log)
        self.running = True
        self.thread = threading.Thread(target=self._loop, name="desk-tracker", daemon=True)
        self.thread.start()
        return True

    def stop(self):
        self.running = False
        if isinstance(self.source, CameraSource):
            self.source.closed = True
        th, self.thread = self.thread, None
        if th is not None and th is not threading.current_thread():
            th.join(2.0)
        if isinstance(self.source, CameraSource):
            self.source.close()
            self.source = None
        OWNS_CAMERA[0] = False
        if self.finder is not None and hasattr(self.finder, "close"):
            self.finder.close()
            self.finder = None
        self._emit(self.gestures.update([], self.clock()))  # end any pinch still open

    def _loop(self):
        misses, last = 0, self.clock()
        while self.running:
            try:
                ok, frame = self.source.read()
            except Exception as e:
                ok, frame, self.last_error = False, None, str(e)
            if not ok or frame is None:
                misses += 1
                if misses == 20:
                    self.log("[desk] camera isn't sending pictures")
                time.sleep(0.1 if misses < 20 else 1.0)
                continue
            misses = 0
            try:
                self.process(frame)
            except Exception as e:
                self.last_error = str(e)
                self.log("[desk] frame failed: {}".format(e))
            now = self.clock()
            gap = now - last
            last = now
            if gap > 0:
                self.fps = 1.0 / gap if not self.fps else self.fps * 0.9 + 0.1 / gap

    def status(self):
        return {"running": self.running, "finder": getattr(self.finder, "name", "none"),
                "fps": round(self.fps, 1), "hands": len(self.hands), "calibrated": self.cal.done,
                "error": self.cal.error, "nudge": list(self.cal.nudge), "last_error": self.last_error}
