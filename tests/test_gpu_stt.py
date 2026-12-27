"""Dec 27: English heard on the PC's GPU (audio/gpu_stt.py), for PC Hikari and the room hub, cloud as backup."""
import base64
import importlib.util
import io
import os
import time
import types
import wave

import numpy as np
import pytest

import room_hub
from audio import gpu_stt, stt
from brain import language

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLIP = np.zeros(16000, np.float32)


class Model:
    """Whisper stand-in: detects `probs`, reads whatever language it's told to."""
    def __init__(self, probs, texts, slow=0.0):
        self.probs, self.texts, self.slow, self.asked = probs, texts, slow, []

    def transcribe(self, audio, language=None, **k):
        self.asked.append((language, k.get("initial_prompt")))
        time.sleep(self.slow)
        lang = language or max(self.probs, key=self.probs.get)
        info = types.SimpleNamespace(language=lang, all_language_probs=list(self.probs.items()))
        return iter([types.SimpleNamespace(text=self.texts.get(lang, "?"))]), info


@pytest.fixture
def gpu(monkeypatch):
    def use(probs, texts, slow=0.0):
        m = Model(probs, texts, slow)
        monkeypatch.setattr(gpu_stt, "_model", m)
        monkeypatch.setattr(gpu_stt, "_rest_until", 0.0)
        return m
    monkeypatch.setattr(gpu_stt, "_model", None)
    monkeypatch.setattr(gpu_stt, "_rest_until", 0.0)
    monkeypatch.setattr(language, "current", lambda: "en")
    monkeypatch.setattr(stt, "_quiet", lambda audio: False)
    stt._ready.set()
    monkeypatch.setattr(stt, "_model", object())
    return use


def test_english_stays_on_the_pc(gpu, monkeypatch):
    m = gpu({"en": 0.95, "ar": 0.01}, {"en": "wire the breadboard"})
    monkeypatch.setattr(stt, "_cloud_first", lambda *a: pytest.fail("went to the cloud"))
    assert stt.transcribe(CLIP) == "wire the breadboard" and stt.last_language == "en"
    assert "breadboard" in m.asked[0][1]   # with his word hint


def test_arabic_goes_to_the_cloud_and_gpu_is_the_fallback(gpu, monkeypatch):
    gpu({"ar": 0.9, "en": 0.05}, {"ar": "كيف الطقس"})
    monkeypatch.setattr(stt, "_cloud_first", lambda *a: ("كيف الطقس اليوم", "ar"))
    assert stt.transcribe(CLIP) == "كيف الطقس اليوم" and stt.last_language == "ar"
    monkeypatch.setattr(stt, "_cloud_first", lambda *a: None)   # offline
    assert stt.transcribe(CLIP) == "كيف الطقس" and stt.last_language == "ar"


def test_no_gpu_means_cloud_as_before(gpu, monkeypatch):
    monkeypatch.setattr(stt, "_cloud_first", lambda *a: ("from groq", "en"))
    assert stt.transcribe(CLIP) == "from groq"


def test_other_languages_are_read_as_english(gpu):
    m = gpu({"cy": 0.6, "en": 0.3, "ar": 0.02}, {"cy": "beth", "en": "turn it off"})
    assert gpu_stt.hear(CLIP) == ("turn it off", "en", True)
    assert [a[0] for a in m.asked] == [None, "en"]


def test_a_busy_gpu_rests_and_gives_its_memory_back(gpu):
    gpu({"en": 1.0}, {"en": "late"}, slow=1.2)
    assert gpu_stt.hear(CLIP, wait=0.1) is None
    assert gpu_stt._model is None and not gpu_stt.ready()


def _wav():
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(bytes(32000))
    return buf.getvalue()


def test_the_hub_gets_english_but_not_arabic(gpu):
    clip = {"wav": base64.b64encode(_wav()).decode()}
    assert room_hub.hear(clip) == {"text": None, "ready": False}
    gpu({"en": 0.99}, {"en": "lights off"})
    assert room_hub.hear(clip) == {"text": "lights off", "ready": True}
    gpu({"ar": 0.9, "en": 0.1}, {"ar": "نور"})
    assert room_hub.hear(clip) == {"text": None, "ready": True}
    assert room_hub.hear(dict(clip, spot=True)) == {"text": "نور", "ready": True}   # "Nour" still wakes him


@pytest.fixture
def nano():
    spec = importlib.util.spec_from_file_location("nano_hub", os.path.join(ROOT, "hub", "nano_hub.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class R:
    def __init__(self, body, status=200):
        self.ok, self.status_code, self.body, self.text, self.headers = status == 200, status, body, "", {}

    def json(self):
        return self.body


def test_hub_asks_the_pc_first_then_the_cloud(nano, monkeypatch):
    pc = nano.PC({"token": "t", "pc": "10.0.0.9"})
    pc.is_up = True
    monkeypatch.setattr(nano, "_PC", [pc])
    monkeypatch.setattr(nano, "_HELPER", [None])
    monkeypatch.setattr(nano, "_turbo_rest", [0.0])
    monkeypatch.setattr(nano, "_stt_rest", [0.0])
    monkeypatch.setattr(nano, "_STT_BUDGET", nano.hub_stt.Budget())
    replies, urls = [], []

    def post(url, **k):
        urls.append("pc" if "10.0.0.9" in url else "groq" if "groq" in url else url)
        return replies.pop(0)
    monkeypatch.setattr(nano.requests, "post", post)
    keys, clip = {"GROQ_API_KEY": "k"}, np.zeros(16000, np.int16)
    replies[:] = [R({"text": "lights off", "ready": True})]
    assert nano.transcribe(clip, keys) == "lights off" and urls == ["pc"]
    replies[:] = [R({"text": None, "ready": True}), R({"text": "from groq"})]   # Arabic: cloud, PC not rested
    assert nano.transcribe(clip, keys) == "from groq" and pc.can_hear()
    replies[:] = [R({"text": None, "ready": False}), R({"text": "from groq"})]  # GPU busy: rested
    assert nano.transcribe(clip, keys) == "from groq" and not pc.can_hear()
    urls.clear()
    replies[:] = [R({"text": "again"})]
    assert nano.transcribe(clip, keys) == "again" and urls == ["groq"]


def test_hub_skips_a_pc_that_is_off(nano):
    pc = nano.PC({"token": "t", "pc": "10.0.0.9"})
    assert not pc.can_hear()
