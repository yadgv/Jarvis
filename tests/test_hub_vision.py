"""Free vision on the hub for the phone camera page (hub/hub_vision.py)."""
import ast
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "hub"))
import hub_vision  # noqa: E402


def test_python_38():
    with open(os.path.join(ROOT, "hub", "hub_vision.py")) as f:
        ast.parse(f.read(), feature_version=(3, 8))


def test_look_explains_why_there_is_no_answer(monkeypatch):
    import camera
    monkeypatch.setattr(camera, "free_look", lambda *a, **k: "A red mug, sir.")
    assert hub_vision.look(b"jpg", "what's this?", {"GROQ_API_KEY": "k"}) == "A red mug, sir."
    assert "couldn't get a picture" in hub_vision.look(b"", "x", {})
    assert "GEMINI_API_KEY" in hub_vision.look(b"jpg", "x", {})
    monkeypatch.setattr(camera, "free_look", lambda *a, **k: None)
    assert "didn't answer" in hub_vision.look(b"jpg", "x", {"GROQ_API_KEY": "k"})
