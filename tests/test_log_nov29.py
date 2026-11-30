"""Fixes from his Nov 29 log: notes ("he's answering", room chatter) no longer block the no-model paths,
and "just stop talking" can't power Jarvis off."""
import pytest

import config
import room_context
from brain import llm
from skills import music

ANSWER = "[He's answering the question you just asked him.]\n"


@pytest.fixture
def mine(monkeypatch):
    monkeypatch.setattr(config, "MY_PLAYLISTS", ["The Playlist", "Performative", "Quran"])
    music._offer["at"] = 0.0
    yield
    music._offer["at"] = 0.0


def _no_model(monkeypatch):
    monkeypatch.setattr(llm, "_chain", lambda *a, **k: (_ for _ in ()).throw(AssertionError("model used")))


def test_light_notes():
    assert llm._light_note("")
    assert llm._light_note(ANSWER)
    assert llm._light_note(room_context.note("Run with them, son. All of your notes."))
    assert llm._light_note(ANSWER + room_context.note("hi there"))
    assert not llm._light_note("[This is his first hello today. Reply to the greeting]\n")
    assert not llm._light_note(room_context.note("x") + "[Earlier you read his screen]\n")


def test_playlist_pick_after_the_question_needs_no_model(mine, monkeypatch):
    _no_model(monkeypatch)
    ran = []
    monkeypatch.setattr(llm.skills, "run", lambda name, args: ran.append((name, args)) or "Playing Performative.")
    llm.think("play some music")
    # "...or Quran?" was a question, so main.py passes the answer note: it used to go to the model.
    assert " ".join(llm.think_stream("Performative.", note=ANSWER)) == "Playing Performative."
    assert ran == [("play_music", {"query": "Performative", "kind": "playlist"})]


def test_skip_song_with_room_chatter_uses_the_media_key(monkeypatch):
    _no_model(monkeypatch)
    ran = []
    monkeypatch.setattr(llm.skills, "run", lambda name, args: ran.append((name, args)) or "Done.")
    monkeypatch.setattr(config, "QUICK_COMMANDS", True, raising=False)
    monkeypatch.setattr(llm, "_media_ambiguous", lambda request, args: False)
    list(llm.think_stream("Skip this song.", note=room_context.note("Run with them, son.")))
    assert ran == [("media", {"action": "next"})]


@pytest.mark.parametrize("text,offered", [
    ("Nevermind, just stop talking.", False),
    ("be quiet", False),
    ("that's all, go to sleep", True),
    ("shut yourself down", True),
    ("turn off please", True),
    ("okay goodbye", True),
    ("open the bypass folder", False),
])
def test_shut_down_only_when_he_says_it(text, offered):
    assert bool(llm._OFF_WORDS.search(text)) == offered
