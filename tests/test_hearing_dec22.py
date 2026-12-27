"""Dec 22: what the PC and hub logs showed about hearing: misheard commands, the wake loop deaf while it checked
short phrases, name spots using up the requests' Groq quota, an empty yes/no taken as "not for me"."""
import importlib
import importlib.util
import os
import sys
import threading
import time
import types

import numpy as np
import pytest

import config
import mishears

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLIP = np.full(8000, 3000, np.int16)


def _nano():
    spec = importlib.util.spec_from_file_location("nano_hub", os.path.join(ROOT, "hub", "nano_hub.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.parametrize("heard,right", [
    ("Walmart. Walmart.", "Wall mode."), ("Hikari, Walmart.", "Hikari, Wall mode."),
    ("Game Moodle on.", "Game mode on."), ("Light Officer.", "Lights off."), ("Let's off.", "Lights off."),
    ("Projectile on.", "Projector on."), ("Desk mood, please.", "Desk mode."),
    ("World Mode.", "Wall mode."),
])
def test_misheard_commands(heard, right):
    assert mishears.fix(heard) == right


@pytest.mark.parametrize("said", [
    "What time does Walmart close?", "Wall mode.", "No, I said wall mode.", "Lights off.", "Game mode on.",
    "Is the game on tonight?", "Thank you.", "", "The lights are off", "Turn the lights off.",
])
def test_everything_else_is_left_alone(said):
    assert mishears.fix(said) == said


def test_repeated_word_hint_is_cut_off():
    vocab = ["breadboard", "capacitor", "GitHub"]
    heard = "Oh, stop. Ow! Talking to Hikari, breadboard, Cue, Talking to Hikari, breadboard, Lazy, GitHub."
    assert mishears.strip_hint(heard, "Hikari", vocab) == "Oh, stop. Ow!"
    assert mishears.strip_hint("Talking to Hikari about breadboard, Arduino.", "Hikari", vocab) == ""
    assert mishears.strip_hint("I was talking to Hikari, okay?", "Hikari", vocab) == "I was talking to Hikari, okay?"


class R:
    def __init__(self, body=None, status=200, headers=None):
        self.ok, self.status_code, self.body, self.text = status == 200, status, body or {}, ""
        self.headers = headers or {}

    def json(self):
        return self.body


def _groq_hub(monkeypatch, post):
    nano = _nano()
    monkeypatch.setattr(nano.requests, "post", post)
    monkeypatch.setattr(nano, "_local_stt_ok", lambda: False)
    monkeypatch.setattr(nano, "_HELPER", [None])
    for name in ("_STT_BUDGET", "_SPOT_BUDGET"):
        monkeypatch.setattr(nano, name, nano.hub_stt.Budget(None))
    return nano


def test_name_spots_never_use_up_the_requests_quota(monkeypatch):
    models = []

    def post(url, **k):
        models.append(k["data"]["model"])
        return R(status=429, headers={"retry-after": "20"})

    nano = _groq_hub(monkeypatch, post)
    keys = {"GROQ_API_KEY": "g"}
    assert nano.transcribe(CLIP, keys, spot=True) == ""
    assert models == [nano.TURBO] and not nano.stt_limited()
    assert nano._turbo_rest[0] - time.time() < 61  # as long as Groq asked (at least a minute), not 15 min
    nano.transcribe(CLIP, keys)
    assert models[1:] == ["whisper-large-v3"]


def test_hub_puts_requests_right_but_not_spots(monkeypatch):
    nano = _groq_hub(monkeypatch, lambda url, **k: R({"text": "Walmart."}))
    assert nano.transcribe(CLIP, {"GROQ_API_KEY": "g"}) == "Wall mode."
    assert nano.transcribe(CLIP, {"GROQ_API_KEY": "g"}, spot=True) == "Walmart."


def test_an_empty_verdict_is_not_a_no(monkeypatch):
    nano = _nano()
    answer = [""]
    monkeypatch.setattr(nano.requests, "post",
                        lambda url, **k: R({"choices": [{"message": {"content": answer[0]}}]}))
    keys = {"GROQ_API_KEY": "g"}
    assert nano.talking_to_me("What time is it?", "It's 9 PM, sir.", keys)
    assert nano.woke_for_me("What time is it?", keys)
    answer[0] = "No."
    assert not nano.talking_to_me("What time is it?", "It's 9 PM, sir.", keys)


def _wait(ear, seconds=5):
    end = time.time() + seconds
    while time.time() < end:
        got = ear.result()
        if got:
            return got
        time.sleep(0.01)


def test_short_phrases_are_heard_without_stopping_the_loop():
    nano = _nano()
    go = threading.Event()
    ear = nano.SpotEar(lambda word, cloud: go.wait(5) and "Hikari")
    t = time.time()
    ear.submit(CLIP)
    assert ear.result() is None and time.time() - t < 1
    go.set()
    text, word = _wait(ear)
    assert text == "Hikari" and word is CLIP


def test_a_slow_check_keeps_only_the_newest_phrase_and_can_be_cleared():
    nano = _nano()
    go, started, heard = threading.Event(), threading.Event(), []

    def hear(word, cloud):
        started.set()
        go.wait(5)
        heard.append(word)
        return word

    ear = nano.SpotEar(hear)
    ear.submit("tv")
    assert started.wait(5)
    ear.clear()          # muted meanwhile: that answer must not wake him
    ear.submit("chat")
    ear.submit("Hikari")
    go.set()
    assert _wait(ear)[0] == "Hikari" and heard == ["tv", "Hikari"] and ear.result() is None


def test_a_check_that_took_too_long_or_crashed_is_dropped():
    nano = _nano()
    now, done = [0.0], threading.Event()

    def hear(word, cloud):
        if word == "bad":
            raise ValueError("no model")
        now[0] += 60 if word == "slow" else 0
        done.set()
        return word

    ear = nano.SpotEar(hear, clock=lambda: now[0])
    ear.submit("slow")
    assert done.wait(5)
    time.sleep(0.05)
    assert ear.result() is None
    ear.submit("bad")
    time.sleep(0.05)
    ear.submit("Hikari")
    assert _wait(ear)[0] == "Hikari"


@pytest.fixture
def ww(monkeypatch):
    import test_wake_on_name as t
    oww = types.ModuleType("openwakeword")
    oww.utils = types.SimpleNamespace(download_models=lambda: None)
    model_mod = types.ModuleType("openwakeword.model")
    model_mod.Model = t.FakeModel
    monkeypatch.setitem(sys.modules, "openwakeword", oww)
    monkeypatch.setitem(sys.modules, "openwakeword.model", model_mod)
    monkeypatch.delitem(sys.modules, "audio.wakeword", raising=False)
    monkeypatch.setattr(config, "WAKE_VERIFIER", None)
    mod = importlib.import_module("audio.wakeword")
    monkeypatch.setattr(mod, "_switch_for", lambda lang: None)
    yield mod
    sys.modules.pop("audio.wakeword", None)


@pytest.mark.parametrize("hinted,plain,groq,wakes", [
    ("Hikari.", "Be sorry.", "Hikari.", True),       # the small model can't spell it, the big one can
    ("Hey Hikari.", "", "Hey, Thakari.", True),
    ("Hikari.", "Sorry.", "Sorry.", False),
    ("Hikari.", "", "", False),                      # Groq resting: as before
    ("Nour.", "No.", "\u0646\u0648\u0631", True),    # Nour is read as Arabic
    ("Nour.", "No.", "\u0644\u0627", False),
])
def test_the_big_model_settles_his_name(ww, monkeypatch, hinted, plain, groq, wakes):
    from audio import stt
    asked = []
    monkeypatch.setattr(stt, "transcribe", lambda a, hints=True, name_check=False, name_hint=True:
                        hinted if name_hint else plain)
    monkeypatch.setattr(stt, "name_second_opinion", lambda a, lang="en": asked.append(lang) or groq)
    assert ww._heard_name(CLIP) is wakes
    assert asked == ["ar" if hinted == "Nour." else "en"]


def test_other_words_and_agreed_names_never_go_to_groq(ww, monkeypatch):
    from audio import stt
    monkeypatch.setattr(stt, "name_second_opinion", lambda *a: pytest.fail("sent to Groq"))
    monkeypatch.setattr(stt, "transcribe", lambda a, **k: "What are you doing?")
    assert not ww._heard_name(CLIP)
    monkeypatch.setattr(stt, "transcribe", lambda a, **k: "Hikari.")
    assert ww._heard_name(CLIP)


def test_mic_that_starts_with_silence_is_not_called_dead(monkeypatch):
    from audio import recorder
    monkeypatch.setattr(config, "MIC_DEVICE", None)
    monkeypatch.setattr(recorder, "_level", lambda d, seconds=0.4: 40.0 if seconds > 1 else 0.0)
    monkeypatch.setattr(recorder.sd, "query_devices", raising=False, value=lambda: pytest.fail("looked elsewhere"))
    assert recorder.check_mic()
