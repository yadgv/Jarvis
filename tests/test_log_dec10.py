"""Dec 10 log: "Yes" to "shut down the PC?" was refused, and "pause the video on my PC" got a fake "Paused it"."""
import pytest

import skills
from brain import offline, permissions
from skills import windows_control as wc


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    permissions._pending.clear()
    monkeypatch.setattr(wc, "IS_WINDOWS", True)
    yield
    permissions._pending.clear()


def test_yes_runs_even_if_the_model_forgets_confirmed(monkeypatch):
    calls = []
    monkeypatch.setattr(wc.subprocess, "run", lambda cmd, **k: calls.append(cmd) or
                        type("R", (), {"returncode": 0, "stdout": "", "stderr": ""})())
    args = {"action": "shut_down"}
    assert skills.run("pc_power", args).startswith("CONFIRM") and not calls
    skills.new_turn("Yes")
    # The model asked again instead of passing confirmed=true; his yes still counts.
    assert "shut down" in skills.run("pc_power", args).lower() and calls


def test_unclear_answer_still_asks(monkeypatch):
    monkeypatch.setattr(wc.subprocess, "run", lambda *a, **k: (_ for _ in ()).throw(AssertionError("ran")))
    skills.run("pc_power", {"action": "shut_down"})
    skills.new_turn("Saved")
    assert skills.run("pc_power", {"action": "shut_down"}).startswith("CONFIRM")


def test_pause_the_video_on_my_pc_is_a_quick_command():
    for t in ("pause the video on my pc", "pause on my pc", "play the video", "stop the video on the computer"):
        assert offline._command(t)[0] == "media", t
