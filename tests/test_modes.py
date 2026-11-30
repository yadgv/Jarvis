import time

import skills
from skills import modes


def _reset(monkeypatch, tmp_path):
    from brain import memory
    monkeypatch.setattr(memory, "MEMORY_DIR", tmp_path, raising=False)
    monkeypatch.setattr(memory, "_read", lambda f, d: d)
    monkeypatch.setattr(memory, "_write", lambda f, d: None)
    modes._game.update(manual=None, auto=False)
    modes._focus.update(until=0.0, timer=None, saved=None)
    modes._held.clear()


def test_focus_starts_and_stops(monkeypatch, tmp_path):
    _reset(monkeypatch, tmp_path)
    out = modes.start_focus({"minutes": 45, "allow_sites": ["youtube"]})
    assert "45 minutes" in out and modes.focus_on()
    assert "youtube" not in modes._focus["sites"] and "reddit" in modes._focus["sites"]
    assert "left" in modes.focus_status()
    assert "off" in modes.stop_focus().lower() and not modes.focus_on()


def test_focus_end_checks_in(monkeypatch, tmp_path):
    _reset(monkeypatch, tmp_path)
    said = []
    monkeypatch.setattr(skills.timers, "announce", modes.gated(said.append))
    modes.start_focus({"minutes": 10})
    skills.timers.announce("Sir, a reminder: call mum.")      # held
    skills.timers.announce("Sir, your tea timer is done.")    # timers still speak
    assert said == ["Sir, your tea timer is done."]
    modes._end(checkin=True)
    assert "focus session is over" in said[1]
    assert "call mum" in said[2]


def test_game_mode_blocks_windows_and_holds_speech(monkeypatch, tmp_path):
    _reset(monkeypatch, tmp_path)
    said = []
    say = modes.gated(said.append)
    modes.set_game_mode({"mode": "on"})
    assert modes.quiet_ui()
    assert "Game mode is on" in skills.run("show_diagram", {})
    say("Sir, you might like this song.")
    assert said == []
    monkeypatch.setattr(skills.timers, "announce", say)
    modes.set_game_mode({"mode": "off"})
    assert said and "song" in said[0]


def test_detection_helpers():
    assert modes.distracting("Funny cats - YouTube - Google Chrome", "", modes.DEFAULT_SITES) == "youtube"
    assert modes.distracting("Home / X - Google Chrome", "", ["x.com"])
    assert not modes.distracting("Canvas - Physics", "https://canvas.com", modes.DEFAULT_SITES)
    assert modes.looks_like_game("Valorant", "valorant.exe", True)
    assert not modes.looks_like_game("YouTube", "chrome.exe", True)
    assert not modes.looks_like_game("Notepad", "notepad.exe", False)


def test_prayer_reminders_still_speak(monkeypatch, tmp_path):
    _reset(monkeypatch, tmp_path)
    said = []
    say = modes.gated(said.append)
    modes.set_game_mode({"mode": "on"})
    say("Sir, Maghrib is in 10 minutes, at 4:42 PM.")
    say("Sir, it's time for Maghrib.")
    modes.set_game_mode({"mode": "auto"})
    assert len(said) == 2
