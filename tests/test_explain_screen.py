"""explain_screen: tutor mode. Free screen text + free models first; picture only when needed."""
import types

import pytest

from skills import screen, sight
from brain import llm, paid, vision


def _seen(text):
    return {"title": "Homework - Chrome", "url": "", "text": text, "selection": "", "html": "", "how": "test"}


def test_text_goes_to_free_models_with_tutor_prompt(monkeypatch):
    calls = []
    monkeypatch.setattr(sight, "read", lambda want_code=False: _seen("Solve for x: 2x + 3 = 11. " * 3))
    monkeypatch.setattr(llm, "complete", lambda system, user, **k: calls.append((system, user)) or "Subtract 3...")
    monkeypatch.setattr(vision, "look", lambda *a, **k: pytest.fail("no picture needed"))
    assert screen.explain_screen({"question": "help me with this"}) == "Subtract 3..."
    system, user = calls[0]
    assert system == screen.TUTOR and "2x + 3 = 11" in user and "help me with this" in user


def test_hint_only(monkeypatch):
    calls = []
    monkeypatch.setattr(sight, "read", lambda want_code=False: _seen("TypeError: 'NoneType' object is not subscriptable"))
    monkeypatch.setattr(llm, "complete", lambda system, user, **k: calls.append(user) or "ok")
    screen.explain_screen({"hint": True})
    assert "hint only" in calls[0]


def test_no_text_uses_free_vision(monkeypatch):
    monkeypatch.setattr(sight, "read", lambda want_code=False: _seen(""))
    monkeypatch.setattr(screen, "capture", lambda: "b64")
    monkeypatch.setattr(screen, "ImageGrab", object())
    monkeypatch.setattr(vision, "look", lambda img, q, system: system == screen.TUTOR and "It's a parabola.")
    assert screen.explain_screen({"question": "explain this graph"}) == "It's a parabola."


def test_claude_asks_first(monkeypatch):
    monkeypatch.setattr(sight, "read", lambda want_code=False: _seen(""))
    monkeypatch.setattr(screen, "capture", lambda: "b64")
    monkeypatch.setattr(screen, "ImageGrab", object())
    monkeypatch.setattr(vision, "look", lambda *a: None)
    monkeypatch.setattr(paid, "allowed", lambda: False)
    monkeypatch.setattr(paid, "asked", lambda r=None: None)
    monkeypatch.setattr(screen, "_client", types.SimpleNamespace())  # must never be called
    with pytest.raises(paid.PaidNeeded):
        screen.explain_screen({"picture": True})


def test_routed_on_explain_words():
    import skills
    assert "explain_screen" in [t["name"] for t in skills.anthropic_tools()]
    assert skills._EXPLAIN.search("what does this error mean")
    assert skills._EXPLAIN.search("I'm stuck on question 4, can you help me with this")
