"""Fixes from his Dec 1 afternoon log."""
import importlib
import os
import sys

import pytest

import skills
from skills import cad, files, pointer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture
def fresh_cad(tmp_path, monkeypatch):
    monkeypatch.setattr(files, "_folder", lambda name: str(tmp_path))
    monkeypatch.setattr(cad, "_saved_in", {"folder": None})
    yield tmp_path


def test_a_change_updates_the_same_file(fresh_cad):
    first = cad._save("cube(10);", "pi case")
    again = cad._save("cube(12);", "pi case", replace=first)
    assert again == first and open(first).read() == "cube(12);"
    assert not os.path.exists(os.path.join(fresh_cad, "Jarvis 3D", "pi case (2).scad"))


def test_a_new_part_still_gets_its_own_file(fresh_cad):
    first = cad._save("a", "pi case")
    assert cad._save("b", "pi case") != first


@pytest.mark.parametrize("text", ["get rid of the mouse", "hide your pointer", "Can you remove the cursor?",
                                  "turn off the arrow"])
def test_hide_pointer_is_routed(text):
    plan = skills.route(text)
    assert ("hide_pointer", {}) in plan["direct"]


def test_hide_pointer_not_for_other_things():
    assert not skills.hide_pointer_intent("hide the whiteboard")
    assert not skills.hide_pointer_intent("point to the search bar")


def test_show_me_how_refuses_hands_on_tasks(monkeypatch):
    from skills import sight
    monkeypatch.setattr(sight, "front_window", lambda: (_ for _ in ()).throw(AssertionError("looked")))
    out = pointer.show_me_how({"task": "wire an LED to an Arduino"})
    assert "isn't something on his screen" in out


def test_open_website_browser_may_be_null():
    from skills import quick_actions
    spec = next(s for s in quick_actions.SKILLS if s["name"] == "open_website")
    assert "null" in spec["parameters"]["properties"]["browser"]["type"]
    # Dec 5 log: Groq refused a call with search=null ("open YouTube on my third monitor").
    assert "null" in spec["parameters"]["properties"]["search"]["type"]


def test_hub_backs_off_longer_on_each_conflict(monkeypatch):
    sys.path.insert(0, os.path.join(ROOT, "hub"))
    tg = importlib.import_module("hub_telegram")
    naps = []

    def call(*a, **k):
        raise RuntimeError("409 Conflict: terminated by other getUpdates request")

    def sleep(s):
        naps.append(s)
        if len(naps) >= 7:
            raise KeyboardInterrupt
    monkeypatch.setattr(tg, "call", call)
    keys = {"TELEGRAM_BOT_TOKEN": "t", "TELEGRAM_ALLOWED_IDS": "1"}
    with pytest.raises(KeyboardInterrupt):
        tg.loop(lambda: keys, lambda: False, lambda t: "", lambda *a: None, sleep=sleep)
    assert naps == [120, 240, 480, 960, 1920, 3600, 3600]
