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


def test_look_tries_in_order_and_explains():
    seen = []
    first = lambda pic, q, keys, log: seen.append("a") or None  # noqa: E731
    second = lambda pic, q, keys, log: seen.append("b") or "A red mug, sir."  # noqa: E731
    assert hub_vision.look(b"jpg", "what's this?", {}, order=(first, second)) == "A red mug, sir."
    assert seen == ["a", "b"]
    assert "couldn't get a picture" in hub_vision.look(b"", "x", {})
    assert "GEMINI_API_KEY" in hub_vision.look(b"jpg", "x", {}, order=())
    assert "didn't answer" in hub_vision.look(b"jpg", "x", {"GROQ_API_KEY": "k"}, order=())


def test_no_key_means_no_call():
    assert hub_vision.gemini(b"jpg", "x", {}) is None and hub_vision.groq(b"jpg", "x", {}) is None
