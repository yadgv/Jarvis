"""Dec 27: fewer answers to room chatter in the follow-up window, and no waiting on the cloud without internet."""
import importlib.util
import os
import time

import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLIP = np.full(8000, 3000, np.int16)
ASKED, TOLD = "Shall I play some music, sir?", "It's 18 degrees and cloudy, sir."


@pytest.fixture
def nano():
    spec = importlib.util.spec_from_file_location("nano_hub", os.path.join(ROOT, "hub", "nano_hub.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.parametrize("text,last", [
    ("yes please", ASKED), ("nah leave it", ASKED), ("the second one", ASKED), ("probably around six", ASKED),
    ("at 7:30", ASKED), ("after my lab", ASKED), ("tomorrow", ASKED), ("set it for 7", ASKED), ("\u0646\u0639\u0645", ASKED),
    ("and tomorrow?", TOLD), ("what about the weekend", TOLD), ("actually make it blue", TOLD), ("That's all.", TOLD),
])
def test_clear_answers_and_follow_ups_need_no_model(nano, text, last):
    assert nano.talking_to_me(text, last, ask=lambda *a: False)


@pytest.mark.parametrize("text,last", [  # heard in his room, or made up in the same shape
    ("There's too much risk.", ASKED), ("Didn't know a clue.", ASKED), ("You might have used...", ASKED),
    ("I've never talked to her. She goes here?", ASKED), ("No, he said tomorrow", ASKED),
    ("And then he's like", TOLD), ("Wait, wait, wait", TOLD), ("Wait, when you put a pot in it", TOLD),
])
def test_chatter_is_checked_first(nano, text, last):
    asked = []
    assert not nano.talking_to_me(text, last, ask=lambda *a: asked.append(1) or False)
    assert asked


@pytest.mark.parametrize("text,ok", [
    ("turn the lights off", True), ("What time is it?", True), ("should I bring a jacket", True),
    ("can you dim the lights", True), ("Thanks.", True), ("See ya.", False), ("I sorta laughed.", False), ("Take use cloud.", False),
    ("What are you doing?", False), ("Is he coming over?", False),
])
def test_only_requests_count_when_the_check_fails(nano, text, ok):
    assert nano.talking_to_me(text, TOLD, ask=lambda *a: None) is ok


def test_the_check_after_a_question_is_the_stricter_one(nano, monkeypatch):
    seen = []

    def post(url, json=None, **k):
        seen.append(json["messages"][0]["content"])
        raise ValueError
    monkeypatch.setattr(nano.requests, "post", post)
    nano._judge("hm", "x" * 300 + ASKED, {"GROQ_API_KEY": "g"})
    nano._judge("hm", TOLD, {"GROQ_API_KEY": "g"})
    assert "The room is noisy" in seen[0] and ASKED in seen[0] and "The room is noisy" not in seen[1]


def test_no_internet_goes_straight_to_this_board(nano, monkeypatch):
    calls, up = [], [False]

    def post(url, **k):
        calls.append(url)
        raise nano.requests.ConnectionError("no route")
    monkeypatch.setattr(nano.requests, "post", post)
    monkeypatch.setattr(nano, "online", lambda: up[0])
    monkeypatch.setattr(nano, "_local_stt_ok", lambda: True)
    monkeypatch.setattr(nano, "_HELPER", [None])

    class Model:
        def transcribe(self, *a, **k):
            return [type("S", (), {"text": "lights off"})()], None
    monkeypatch.setattr(nano, "_local_whisper", {"base.en": Model(), "tiny.en": Model()})
    keys = {"GROQ_API_KEY": "g", "CLOUDFLARE_API_TOKEN": "c", "CLOUDFLARE_ACCOUNT_ID": "a", "GEMINI_API_KEY": "m"}
    assert nano.transcribe(CLIP, keys) == "lights off" and len(calls) == 1  # Groq failed: the others aren't tried
    assert nano.transcribe(CLIP, keys) == "lights off" and len(calls) == 1  # known now: not even Groq
    assert nano._judge("hm", TOLD, keys) is None and len(calls) == 1
    v = nano.Voice.__new__(nano.Voice)
    v.device, v.key, v.voice, v.model, v.fish_failed_at = "pulse", "k", "v", "s1", 0
    spoken = []
    monkeypatch.setattr(v, "_local", spoken.append)
    v.say("Something new, sir.")
    assert spoken and len(calls) == 1 and v.fish_failed_at == 0  # Fish isn't blamed, so it's back at once
    nano._offline_until[0] = 0.0
    up[0] = True  # a blip on one service: the internet is fine
    nano.note_drop(nano.requests.ConnectionError("blip"))
    assert not nano.offline()


def test_a_drop_is_noticed_once_and_cleared(nano, monkeypatch):
    nw, down, ok = nano.net_watch, [], [False]
    w = nw.NetWatch(lambda: ok[0], lambda s: None, lambda *a: None, link=lambda: True, on_down=lambda: down.append(1))
    for t in range(100, 120, 2):
        w.step(t)
    assert down == [1]
    hub = nano.Hub.__new__(nano.Hub)
    timers = []
    monkeypatch.setattr(nano.threading, "Timer",
                        lambda s, f: timers.append(f) or type("T", (), {"start": lambda self: None})())
    monkeypatch.setattr(nano, "online", lambda: False)
    hub.role = "camera"
    hub._net_down()
    assert not nano.offline()
    hub.role = "ai"
    hub._net_down()
    assert nano.offline() and len(timers) == 1


def test_long_replies_start_after_the_first_sentence(nano, monkeypatch):
    order = []

    class Player:
        def __init__(self, *a, **k):
            order.append("play")
            self.stdin = self

        def write(self, pcm):
            order.append(pcm)

        def close(self):
            order.append("close")

        def wait(self, timeout=None):
            pass
    monkeypatch.setattr(nano.subprocess, "Popen", Player)
    monkeypatch.setattr(nano, "piper_pcm", lambda t: order.append("make") or t.encode())
    v = nano.Voice.__new__(nano.Voice)
    v.device = "pulse"
    v._local("Yes, sir. Your timer has ten minutes left. The pasta one is done.")
    assert order == ["make", "play", b"Yes, sir. Your timer has ten minutes left.",
                     "make", b"The pasta one is done.", "close"]
    assert nano.backup_voice.sentences("It's 7.5 degrees, sir.") == ["It's 7.5 degrees, sir."]
