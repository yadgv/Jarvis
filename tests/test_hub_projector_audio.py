"""Projector speaker (HDMI audio on the camera Nano), music played there from the AI Nano, screen kept awake."""
import importlib.util
import os
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, "hub", name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


nano = _load("nano_hub")
proj = _load("hub_projector")


class _Done:
    def __init__(self, out="", code=0):
        self.stdout, self.returncode = out.encode(), code


def _pactl(sinks, cards="", profile_ok=True, hdmi_after=""):
    calls = []

    def run(cmd, **kw):
        calls.append(cmd)
        if cmd[:3] == ["pactl", "list", "short"]:
            if cmd[3] == "sinks":
                return _Done(hdmi_after if any(c[:2] == ["pactl", "set-card-profile"] for c in calls) else sinks)
            if cmd[3] == "sources":
                return _Done("1\talsa_input.usb-046d_C510-02.analog-mono\tmodule\n")
            return _Done(cards)
        if cmd[:2] == ["pactl", "set-card-profile"]:
            return _Done(code=0 if profile_ok else 1)
        return _Done()
    return run, calls


def test_camera_nano_picks_hdmi_sink(monkeypatch):
    run, calls = _pactl("0\talsa_output.platform-70030000.hda.hdmi-stereo\tmodule\n"
                        "1\talsa_output.platform-sound.analog-stereo\tmodule\n")
    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(nano, "env_keys", lambda path=None: {})
    monkeypatch.delenv("PULSE_SINK", raising=False)
    assert nano.pulse_devices() == ("pulse", "pulse")
    assert os.environ["PULSE_SINK"] == "alsa_output.platform-70030000.hda.hdmi-stereo"
    assert ["pactl", "set-default-sink", os.environ["PULSE_SINK"]] in calls


def test_hdmi_profile_switched_on_when_missing(monkeypatch):
    run, calls = _pactl("1\talsa_output.platform-sound.analog-stereo\tmodule\n",
                        cards="0\talsa_card.platform-70030000.hda\tmodule\n",
                        hdmi_after="2\talsa_output.platform-70030000.hda.hdmi-stereo\tmodule\n")
    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(nano, "env_keys", lambda path=None: {})
    nano.pulse_devices()
    assert ["pactl", "set-card-profile", "alsa_card.platform-70030000.hda", "output:hdmi-stereo"] in calls
    assert os.environ["PULSE_SINK"].endswith("hdmi-stereo")


def test_emeet_still_wins_and_hub_sink_forces(monkeypatch):
    sinks = "0\talsa_output.platform-70030000.hda.hdmi-stereo\tm\n1\talsa_output.usb-EMEET_M0-00.analog-stereo\tm\n"
    run, _ = _pactl(sinks)
    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(nano, "env_keys", lambda path=None: {})
    nano.pulse_devices()
    assert "EMEET" in os.environ["PULSE_SINK"]
    monkeypatch.setattr(nano, "env_keys", lambda path=None: {"HUB_SINK": "hdmi"})
    nano.pulse_devices()
    assert "hdmi" in os.environ["PULSE_SINK"]


class _Helper:
    state = {"token": "t"}


def test_ai_nano_sends_music_to_camera_nano(monkeypatch):
    for n in nano.MUSIC_CALLS + ("playing", "now_playing"):
        monkeypatch.setattr(nano.music, n, getattr(nano.music, n))
    monkeypatch.setattr(nano.music, "play", lambda q: "local " + q)
    monkeypatch.setattr(nano, "env_keys", lambda path=None: {})
    ai = nano.Hub.__new__(nano.Hub)
    ai.role, ai.helper = "ai", _Helper()
    sent = []
    ai._peer = lambda body, timeout=None: sent.append(body) or {"music": "Playing " + body["music"][1],
                                                                "playing": True, "title": body["music"][1]}
    ai._music_to_peer()
    assert nano.music.play("bohemian rhapsody") == "Playing bohemian rhapsody"
    assert sent == [{"music": ["play", "bohemian rhapsody"]}]
    assert nano.music.playing() is True and nano.music.now_playing() == "bohemian rhapsody"
    assert nano.music.handle("what time is it") is None and len(sent) == 1  # no trip for non-music


def test_ai_nano_plays_here_when_camera_nano_down(monkeypatch):
    for n in nano.MUSIC_CALLS + ("playing", "now_playing"):
        monkeypatch.setattr(nano.music, n, getattr(nano.music, n))
    monkeypatch.setattr(nano.music, "play", lambda q: "local " + q)
    monkeypatch.setattr(nano, "env_keys", lambda path=None: {})
    ai = nano.Hub.__new__(nano.Hub)
    ai.role, ai.helper = "ai", _Helper()
    ai._peer = lambda body, timeout=None: None
    ai._music_to_peer()
    assert nano.music.play("x") == "local x"
    assert nano.music.playing() is False


def test_camera_nano_answers_music_peer(monkeypatch):
    monkeypatch.setattr(nano.music, "handle", lambda t: "Music off, sir.")
    cam = nano.Hub.__new__(nano.Hub)
    cam.role, cam.helper = "camera", _Helper()
    r = cam._from_peer("t", {"music": ["handle", "stop the music"]})
    assert r["music"] == "Music off, sir." and "playing" in r
    assert cam._from_peer("t", {"music": ["os.system", "x"]})["music"] is None


def test_screen_awake_runs_xset_and_gsettings():
    calls = []

    def run(cmd, **kw):
        calls.append((cmd, kw["env"].get("DISPLAY")))
        return _Done()
    assert proj.screen_awake_once(run=run, env={}) is True
    cmds = [c for c, _ in calls]
    assert ["xset", "-dpms"] in cmds and ["xset", "s", "off"] in cmds
    assert ["gsettings", "set", "org.gnome.desktop.session", "idle-delay", "0"] in cmds
    assert all(d == ":0" for _, d in calls)


def test_keep_screen_on_skipped_with_presence_monitor(monkeypatch):
    monkeypatch.setattr(proj, "_AWAKE", [False])
    monkeypatch.setenv("HUB_PRESENCE_MONITOR", "1")
    assert proj.keep_screen_on(log=lambda *a: None) is False
