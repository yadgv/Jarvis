"""Fewer free-model calls (Groq 429s, Dec 1): finished background jobs are spoken with no model."""
import types

import pytest

from skills import background


def _task(result, state="done", label="Designing the 3D part"):
    return types.SimpleNamespace(result=result, state=state, label=label, id=1)


def test_3d_result_is_a_plain_line():
    t = _task(r"Saved C:\Users\ziada\Jarvis 3D\raspberry_pi_case.scad; the STL for the slicer is "
              r"C:\Users\ziada\Jarvis 3D\raspberry_pi_case.stl; it's in the 3D viewer. Tell him it's ready.")
    line = background.spoken_result(t)
    assert line.startswith("Sir, designing the 3D part is done. Saved raspberry pi case.scad.")
    assert "C:\\" not in line and "Tell him" not in line


@pytest.mark.parametrize("result,state", [
    ("The make_3d_model tool failed: disk full", "failed"),
    ("Ask him which course he means.", "done"),
    ("", "done"),
])
def test_needs_the_model(result, state):
    assert background.spoken_result(_task(result, state)) == ""


def test_spoken_result_goes_straight_to_the_inbox(monkeypatch):
    import ui_events
    put = []
    monkeypatch.setattr(ui_events, "gui_active", True, raising=False)
    monkeypatch.setattr(ui_events.inbox, "put", put.append)
    from skills import phone
    monkeypatch.setattr(phone, "notify", lambda text: False)
    background._announce(_task("Saved Documents/Jarvis Docs/Notes.docx and opened it.", label="Making notes"))
    assert put == [("task_result", background.SAY + "Sir, making notes is done. Saved Notes.docx and opened it.")]


def test_main_says_it_without_the_model(monkeypatch):
    import main
    said = []
    monkeypatch.setattr(main, "say", said.append)
    monkeypatch.setattr(main, "respond", lambda *a, **k: (_ for _ in ()).throw(AssertionError("model used")))
    assert main.tell_task_result(background.SAY + "Sir, it's done.", None) is False
    assert said == ["Sir, it's done."]
