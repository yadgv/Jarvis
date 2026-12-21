"""Speech-to-text: Groq large Whisper first, Cohere for Arabic, local Whisper as fallback."""
import types

import numpy as np
import pytest
import requests

import config
from audio import stt
from brain import network


class Local:
    def __init__(self):
        self.calls = 0

    def transcribe(self, audio, **k):
        self.calls += 1
        info = types.SimpleNamespace(language="en", all_language_probs=[("en", 0.9)])
        return iter([types.SimpleNamespace(text="local words")]), info


class R:
    def __init__(self, body, status=200):
        self.ok, self.status_code, self.body, self.headers, self.text = status == 200, status, body, {}, ""

    def json(self):
        return self.body


@pytest.fixture
def setup(monkeypatch):
    local = Local()
    monkeypatch.setattr(stt, "_model", local)
    stt._ready.set()
    monkeypatch.setattr(stt, "_rest", {"groq": 0.0, "groq_turbo": 1e18, "cohere": 0.0})  # turbo: its own test
    monkeypatch.setattr(stt, "_strikes", {"groq": 0, "cohere": 0})
    monkeypatch.setattr(stt, "_quiet", lambda audio: False)   # tests send zeros as "speech"
    monkeypatch.setattr(config, "GROQ_API_KEY", "gsk_test", raising=False)
    monkeypatch.setattr(config, "COHERE_API_KEY", None, raising=False)
    monkeypatch.setattr(config, "STT_ENGINE", "cloud", raising=False)
    monkeypatch.setattr(network, "online", lambda: True)
    from brain import language
    monkeypatch.setattr(language, "current", lambda: "en")
    calls = []

    def post(replies):
        def fake(url, **k):
            calls.append((url, k["data"]))
            return replies.pop(0)
        monkeypatch.setattr(requests, "post", fake)
    return local, calls, post


def test_english_goes_to_groq_large_with_word_hint(setup):
    local, calls, post = setup
    post([R({"text": "wire the breadboard", "language": "english"})])
    assert stt.transcribe(np.zeros(16000, np.float32)) == "wire the breadboard"
    url, data = calls[0]
    assert "groq" in url and data["model"] == "whisper-large-v3" and "breadboard" in data["prompt"]
    assert local.calls == 0 and stt.last_language == "en"


def test_local_setting_never_sends_audio(setup, monkeypatch):
    local, calls, post = setup
    monkeypatch.setattr(config, "STT_ENGINE", "local")
    post([])
    assert stt.transcribe(np.zeros(16000, np.float32)) == "local words"
    assert not calls


def test_groq_quota_falls_back_to_local_and_rests(setup):
    local, calls, post = setup
    post([R({}, 429)])
    assert stt.transcribe(np.zeros(16000, np.float32)) == "local words"
    assert stt.transcribe(np.zeros(16000, np.float32)) == "local words"
    assert len(calls) == 1   # resting: no second wasted call


def test_arabic_goes_to_cohere_when_key_set(setup, monkeypatch):
    local, calls, post = setup
    monkeypatch.setattr(config, "COHERE_API_KEY", "co_test")
    post([R({"text": "شو الوقت", "language": "arabic"}), R({"text": "كم الساعة؟"})])
    assert stt.transcribe(np.zeros(16000, np.float32)) == "كم الساعة؟"
    assert "cohere" in calls[1][0] and calls[1][1]["language"] == "ar"
    assert stt.last_language == "ar"


def test_other_language_is_read_again_as_current(setup):
    local, calls, post = setup
    post([R({"text": "konnichiwa", "language": "japanese"}), R({"text": "good night", "language": "english"})])
    assert stt.transcribe(np.zeros(16000, np.float32)) == "good night"
    assert calls[1][1]["language"] == "en"


def test_hub_sends_arabic_to_cohere(monkeypatch):
    import importlib.util
    import os
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hub", "nano_hub.py")
    spec = importlib.util.spec_from_file_location("nano_hub", path)
    nano_hub = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(nano_hub)
    replies = [R({"text": "شو الوقت"}), R({"text": "كم الساعة؟"})]
    urls = []
    monkeypatch.setattr(nano_hub.requests, "post", lambda url, **k: urls.append(url) or replies.pop(0))
    keys = {"GROQ_API_KEY": "gsk", "COHERE_API_KEY": "co"}
    assert nano_hub.transcribe(np.zeros(16000, np.int16), keys) == "كم الساعة؟"
    assert "cohere" in urls[1]


def test_429_rests_longer_each_time_and_local_hears_him(setup, monkeypatch):
    """Dec 10: Groq's free Whisper limit hit. Local Whisper hears him, and the rest doubles on
    repeated 429s so a used-up daily quota isn't asked again every minute."""
    import time
    local, calls, post = setup
    lim = R({}, status=429)
    lim.headers = {"retry-after": "30"}
    post([lim])
    assert stt.transcribe(np.zeros(16000, np.float32)) == "local words"
    first = stt._rest["groq"] - time.time()
    assert 20 < first <= 31
    assert stt.transcribe(np.zeros(16000, np.float32)) == "local words"
    assert len(calls) == 1   # resting: no cloud call
    stt._rest["groq"] = 0.0
    lim2 = R({}, status=429)
    lim2.headers = {"retry-after": "30"}
    post([lim2])
    stt.transcribe(np.zeros(16000, np.float32))
    assert stt._rest["groq"] - time.time() > 50   # second 429 in a row: twice as long
    assert stt._cloud_transcribe(np.zeros(16000, np.float32)) == ""   # the Arabic retry respects the rest too


def test_room_hum_skips_the_cloud():
    hum = (np.random.uniform(-0.002, 0.002, 16000)).astype(np.float32)
    assert stt._quiet(hum)
    speech = (np.sin(np.arange(16000) / 5.0) * 0.2).astype(np.float32)
    assert not stt._quiet(speech)
    assert not stt._quiet((speech * 32767).astype(np.int16))


def test_turbo_hears_when_large_v3_is_rate_limited(setup, monkeypatch):
    """Dec 21: one Groq key on the PC and both Nanos; large-v3 said 429 for hours. Turbo has its own quota."""
    stt._rest["groq_turbo"] = 0.0
    models = []

    def post(url, data=None, **k):
        models.append(data["model"])
        if data["model"] == "whisper-large-v3":
            return R({}, status=429)
        return R({"text": "lights off", "language": "english"})
    monkeypatch.setattr(requests, "post", post)
    monkeypatch.setattr(network, "online", lambda: True)
    assert stt._groq(np.zeros(1600, dtype=np.float32)) == ("lights off", "en")
    assert models == ["whisper-large-v3", "whisper-large-v3-turbo"]
