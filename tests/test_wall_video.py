"""Wall mode video loop (projector/wall/video.py) and the Dec 16 gesture jitter fixes."""
import os
import time

from projector.wall import video as wv


class _Proc:
    def __init__(self, life=None):
        self.life, self.born, self.returncode, self.killed = life, time.monotonic(), None, False

    def poll(self):
        if self.killed or (self.life is not None and time.monotonic() - self.born > self.life):
            self.returncode = 0
            return 0
        return None

    def terminate(self):
        self.killed = True

    def wait(self, timeout=None):
        return 0

    def kill(self):
        self.killed = True


class _Run:
    def __init__(self, folder):
        self.calls, self.folder = [], folder

    def __call__(self, cmd, **kw):
        self.calls.append(cmd)
        out = cmd[cmd.index("-o") + 1].replace("%(ext)s", "mp4")
        open(out, "w").close()

        class R:
            returncode, stderr = 0, ""
        return R()


def _video(tmp_path, monkeypatch, which, procs, **kw):
    monkeypatch.setattr(wv, "cache_dir", lambda: str(tmp_path))
    run = _Run(tmp_path)

    def popen(cmd, **k):
        p = procs.pop(0) if procs else _Proc()
        p.cmd = cmd
        popen.made.append(p)
        return p
    popen.made = []
    v = wv.WallVideo(url=wv.DEFAULT_URL, sound=False, height=720, log=lambda *_: None, popen=popen, run=run,
                     which=which, tool="yt-dlp", **kw)
    v.poll = 0.01
    return v, run, popen


def _wait(cond, s=3.0):
    end = time.monotonic() + s
    while time.monotonic() < end and not cond():
        time.sleep(0.01)
    return cond()


def test_default_url_and_id():
    assert wv.DEFAULT_URL.endswith("h8UpC5JbMU0")
    assert wv.video_id(wv.DEFAULT_URL) == "h8UpC5JbMU0"


def test_downloads_once_then_loops_with_mpv(tmp_path, monkeypatch):
    monkeypatch.setattr(wv, "jetson", lambda: False)
    v, run, popen = _video(tmp_path, monkeypatch, lambda n: n == "mpv", [])
    v.start()
    assert _wait(lambda: v.state == "playing")
    cmd = popen.made[0].cmd
    assert cmd[0] == "mpv" and "--loop-file=inf" in cmd and "--fs" in cmd and "--mute=yes" in cmd
    assert "avc1" in run.calls[0][run.calls[0].index("-f") + 1]
    v.stop()
    assert popen.made[0].killed and v.state == "stopped"
    v2, run2, _ = _video(tmp_path, monkeypatch, lambda n: n == "mpv", [])
    v2.start()
    assert _wait(lambda: v2.state == "playing")
    assert run2.calls == []  # cached
    v2.stop()


def test_jetson_hardware_decoder_restarts_each_pass(tmp_path, monkeypatch):
    monkeypatch.setattr(wv, "jetson", lambda: True)
    procs = [_Proc(life=3.2), _Proc()]
    v, _, popen = _video(tmp_path, monkeypatch, lambda n: n in ("mpv", "gst-launch-1.0"), procs)
    v.start()
    assert _wait(lambda: len(popen.made) == 2, 6)
    assert popen.made[0].cmd[0] == "gst-launch-1.0" and "nvv4l2decoder" in popen.made[0].cmd
    assert popen.made[1].cmd[0] == "gst-launch-1.0"  # one pass ended -> played again
    v.stop()


def test_broken_player_falls_to_next_then_fails(tmp_path, monkeypatch):
    monkeypatch.setattr(wv, "jetson", lambda: True)
    procs = [_Proc(life=0), _Proc(life=0), _Proc(life=0), _Proc(life=0)]
    v, _, popen = _video(tmp_path, monkeypatch, lambda n: n in ("mpv", "gst-launch-1.0"), procs)
    v.start()
    assert _wait(lambda: v.failed, 5)
    assert [p.cmd[0] for p in popen.made] == ["gst-launch-1.0"] * 2 + ["mpv"] * 2


def test_no_player_fails_so_scenes_show(tmp_path, monkeypatch):
    v, _, _ = _video(tmp_path, monkeypatch, lambda n: False, [])
    v.start()
    assert _wait(lambda: v.failed)


def test_wall_mode_plays_video_and_scene_request_stops_it(monkeypatch):
    from projector.wall import mode as wm
    made = []

    class Fake:
        def __init__(self):
            self.failed, self.state, self.stopped = "", "playing", False
            made.append(self)

        def enabled(self):
            return True

        def start(self):
            return True

        def stop(self):
            self.stopped = True
    monkeypatch.setattr(wv, "WallVideo", Fake)
    monkeypatch.setattr(wm, "save_state", lambda **k: None)
    w = wm.WallMode(live=False)
    w.live = True
    w.ctx = None
    w.start()
    assert made and w.video_on() and w.scene_name() == "the wall video"
    w.update(0.03)  # scenes rest while the video plays
    w.set_scene("aurora")
    assert made[0].stopped and w.video is None
    assert w.play_video() and len(made) == 2
    w.stop()
    assert made[1].stopped


def test_desk_hand_dropout_keeps_the_pinch():
    from projector.desk.gestures import Gestures
    from projector.desk.hands import Hand
    g = Gestures()

    def pinching():
        h = Hand((0.5, 0.5), (0.5, 0.6), 0.1, 2, (0.51, 0.5), None, "", 1.0)
        h.id = 1
        return h
    kinds = [e.kind for e in g.update([pinching()], 0.0)]
    assert "pinch_start" in kinds
    assert all(e.kind != "pinch_end" for e in g.update([], 0.1))   # GPU skipped a frame
    kinds = [e.kind for e in g.update([pinching()], 0.2)]
    assert "pinch_start" not in kinds and "pinch_move" in kinds
    assert [e.kind for e in g.update([], 0.6)] == ["pinch_end"]   # really gone


def test_gpu_live_never_mixes_in_skin_finder():
    from projector.desk.eye import EyeHands

    class Gpu:
        def live(self):
            return True

    class Eye:
        gpu, skel, skel_at = Gpu(), None, 0.0

        def clock(self):
            return 10.0

    class Skin:
        def detect(self, f, t):
            raise AssertionError("skin finder used while the GPU is live")
    h = EyeHands(Eye(), cv2=False)
    h.fallback = Skin()
    assert h.detect(None, 10.0) == [] and h.used == "gpu"


def test_gesture_shortcut_fires_once_per_hold():
    import camera_kit
    g = camera_kit.GestureHold(hold=0.5, gap=1.0)
    fired = [g.feed("thumbs_up", t / 10) for t in range(0, 100)]  # held 10 s
    assert fired.count("thumbs_up") == 1
    g.feed(None, 12.0)  # hand down for 2 s (a shorter loss is the GPU blinking, Dec 22)
    assert g.feed("thumbs_up", 12.5) is None and g.feed("thumbs_up", 13.1) == "thumbs_up"


def test_gesture_shortcuts_rest_in_desk_mode():
    import camera_kit
    assert camera_kit._desk_hands(type("E", (), {"want_hands": staticmethod(lambda: "always")})())
    assert not camera_kit._desk_hands(type("E", (), {"want_hands": None})())


def test_hand_control_fires_once_until_hand_drops():
    import camera
    p = camera.PalmHold(hold=0.5, cooldown=1.0)
    palm = ((0.4, 0.5, 0.4, 0.5), 5)
    hits = [p.feed(palm, t / 10) for t in range(0, 100)]
    assert sum(1 for h in hits if h) == 1
    p.feed(None, 11.0)  # lost for a second (the GPU does that to a resting hand): not down yet
    assert not any(p.feed(palm, 11.0 + t / 10) for t in range(1, 10))
    p.feed(None, 14.0)
    assert any(p.feed(palm, 14.0 + t / 10) for t in range(1, 10))
