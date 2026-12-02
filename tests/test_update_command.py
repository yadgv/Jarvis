"""'Update yourself' runs the updater with no model (Dec 1: the model said 'I'm now running the latest
version' when a restart was still needed, and the second time it called no tool at all)."""
import pytest

import config
from brain import llm, offline


@pytest.mark.parametrize("text", ["Update yourself", "update yourself please", "Check for updates"])
def test_update_is_a_quick_command(text):
    assert offline._command(offline._clean(text)) == ("update_hikari", {})


def test_update_my_calendar_is_not(text="update my calendar"):
    assert offline._command(offline._clean(text)) is None


def test_update_reply_is_the_tool_result(monkeypatch):
    monkeypatch.setattr(config, "QUICK_COMMANDS", True, raising=False)
    monkeypatch.setattr(llm, "_chain", lambda *a, **k: (_ for _ in ()).throw(AssertionError("model used")))
    monkeypatch.setattr(llm.skills, "run",
                        lambda name, args: "I've updated myself to v2026.12.01-24. Restart me to use it.")
    assert " ".join(llm.think_stream("Update yourself")) == "I've updated myself to v2026.12.01-24. Restart me to use it."
