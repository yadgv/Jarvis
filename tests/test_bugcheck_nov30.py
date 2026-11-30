"""Bug check after the Nov 30 features: how they interact."""
import numpy as np

from audio import wake_reply
from skills import habits, modes


def test_wake_reply_echo_is_dropped_once(monkeypatch):
    monkeypatch.setattr(wake_reply, "phrases", lambda: ("Sir?", "Yes, sir?", "Yes?"))
    wake_reply._echo = True
    assert wake_reply.strip_echo("Yes, sir? Turn on the lights.") == "Turn on the lights."
    assert wake_reply.strip_echo("Yes.") == "Yes."   # a later answer is kept
    wake_reply._echo = True
    assert wake_reply.strip_echo("What's the weather?") == "What's the weather?"


def test_game_mode_offer_only_takes_short_answers(monkeypatch):
    monkeypatch.setattr(modes, "_game", {"on": False, "asked": 1, "asked_at": 0.0, "open": False})
    monkeypatch.setattr(modes, "_release_held", lambda: None)

    def ask():
        modes._game.update(open=True, asked_at=__import__("time").time(), on=False)
    ask()
    assert modes.quick("please open chrome") is None
    assert modes.quick("okay what's the weather") is None
    assert not modes.game_on()
    assert modes.quick("yes please") and modes.game_on()
    modes._game["on"] = False
    ask()
    assert modes.quick("no thanks") == "Okay, no game mode."


def test_add_minutes_to_timer_isnt_a_goal(monkeypatch):
    monkeypatch.setattr(habits, "_load", lambda: {"habits": {}, "goals": {"read books": {"done": 0}}, "asked": {}})
    assert habits.parse("add 5 minutes to the timer") is None
    assert habits.parse("add 1 to my read books goal")[0] == "goal_progress"
