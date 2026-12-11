"""Dec 11: hub hearing when Groq rests (Cloudflare / Gemini / base.en) and the random-mute fixes."""
import importlib.util
import os
import time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, "hub", name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class R:
    def __init__(self, body=None, status=200):
        self.ok, self.status_code, self.body, self.text = status == 200, status, body or {}, ""
        self.headers = {"retry-after": "30"}

    def json(self):
        return self.body


def test_groq_resting_falls_to_cloudflare_then_gemini(monkeypatch):
    nano = _load("nano_hub")
    urls = []

    def post(url, **k):
        urls.append(url)
        if "groq" in url:
            return R(status=429)
        if "cloudflare" in url:
            assert "initial_prompt" in k["json"]  # a request (not a spot) gets the vocabulary
            return R(status=500)
        return R({"candidates": [{"content": {"parts": [{"text": "turn the lights off"}]}}]})

    monkeypatch.setattr(nano.requests, "post", post)
    monkeypatch.setattr(nano.hub_stt.requests, "post", post)
    monkeypatch.setattr(nano, "_local_stt_ok", lambda: False)
    monkeypatch.setattr(nano, "_HELPER", [None])
    monkeypatch.setattr(nano, "_stt_rest", [0.0])
    monkeypatch.setattr(nano, "_stt_strikes", [0])
    keys = {"GROQ_API_KEY": "g", "CLOUDFLARE_API_TOKEN": "c", "CLOUDFLARE_ACCOUNT_ID": "a", "GEMINI_API_KEY": "m"}
    assert nano.transcribe(np.zeros(1600, dtype=np.int16), keys) == "turn the lights off"
    assert ["groq" in urls[0], "cloudflare" in urls[1], "generativelanguage" in urls[2]] == [True] * 3
    urls.clear()
    nano.transcribe(np.zeros(1600, dtype=np.int16), keys)
    assert "groq" not in urls[0]  # resting: straight to the fallbacks


def test_spots_get_no_hint_and_never_gemini(monkeypatch):
    nano = _load("nano_hub")
    seen = []

    def post(url, **k):
        seen.append((url, k.get("json") or k.get("data")))
        return R({"result": {"text": "Hikari"}})

    monkeypatch.setattr(nano.hub_stt.requests, "post", post)
    monkeypatch.setattr(nano, "_local_stt_ok", lambda: False)
    monkeypatch.setattr(nano, "_HELPER", [None])
    monkeypatch.setattr(nano, "_stt_rest", [time.time() + 100])
    keys = {"GROQ_API_KEY": "g", "CLOUDFLARE_API_TOKEN": "c", "CLOUDFLARE_ACCOUNT_ID": "a", "GEMINI_API_KEY": "m"}
    assert nano.transcribe(np.zeros(1600, dtype=np.int16), keys, spot=True) == "Hikari"
    assert len(seen) == 1 and "initial_prompt" not in seen[0][1]


def test_hint_echo_is_dropped():
    stt = _load("hub_stt")
    assert stt.echoes_hint("Hikari, Nour, Govee, Telegram.")
    assert not stt.echoes_hint("Hikari turn on the Govee light")


def test_local_model_choice(monkeypatch):
    stt = _load("hub_stt")
    monkeypatch.setattr(stt, "free_mb", lambda: 900)
    assert stt.local_model({}) == "base.en" and stt.local_model({}, spot=True) == "tiny.en"
    assert stt.local_model({"HUB_LOCAL_STT_MODEL": "small.en"}) == "small.en"
    monkeypatch.setattr(stt, "free_mb", lambda: 200)
    assert stt.local_model({}) == "tiny.en"  # low RAM: don't starve the hub


def _button(m, reads):
    it = iter(reads)
    logs, pressed = [], []
    m.watch_button(216, log=logs.append, on_press=pressed.append, read=lambda: next(it), sleep=lambda s: None,
                   loops=len(reads))
    return pressed, logs


def test_button_ignores_blips_and_a_pin_stuck_high(tmp_path):
    mute = _load("mute")
    m = mute.Mute(str(tmp_path / "m.json"), clock=time.time)
    # single-read blips (a floating pin) are not presses
    assert _button(m, [0, 0, 0, 1, 0, 1, 0, 0, 1, 0, 0])[0] == [] and not m.active()
    # starts pressed (stuck high): ignored until released
    assert _button(m, [1] * 10)[0] == [] and not m.active()
    # a real press: held, after a release
    assert _button(m, [0, 0, 0, 1, 1, 1, 1, 0, 0, 0])[0] == [True] and m.active()


def test_loose_button_turns_itself_off_and_unmutes(tmp_path):
    mute = _load("mute")
    m = mute.Mute(str(tmp_path / "m.json"), clock=time.time)
    reads = [0, 0, 0] + [1, 1, 1, 0, 0, 0] * 6
    pressed, logs = _button(m, reads)
    assert len(pressed) == 3 and m.button_off and not m.active()
    assert any("loose" in line for line in logs)


def test_mute_logs_why(tmp_path):
    mute = _load("mute")
    logs = []
    m = mute.Mute(str(tmp_path / "m.json"), log=logs.append)
    m.handle("stop listening", why="telegram")
    assert m.active() and "telegram" in logs[-1]


def test_wave_does_not_mute_but_unmutes(monkeypatch, tmp_path):
    nano = _load("nano_hub")
    hub = nano.Hub.__new__(nano.Hub)
    said = []
    hub.voice = type("V", (), {"say": lambda self, t: said.append(t)})()
    hub.mute = nano.mute.Mute(str(tmp_path / "m.json"))
    monkeypatch.setattr(nano.music, "playing", lambda: False)
    monkeypatch.setattr(nano, "env_keys", lambda: {})
    monkeypatch.delenv("HUB_WAVE_MUTE", raising=False)
    hub._camera_wave()
    assert not hub.mute.active() and said == []
    hub.mute.set(True)
    hub._camera_wave()
    assert not hub.mute.active() and said == ["Listening, sir."]
