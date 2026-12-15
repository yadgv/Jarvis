"""Open loops: 'I need to X tomorrow' sets a reminder by itself (brain/open_loops.py)."""
from datetime import datetime, timedelta

import config
from brain import llm, open_loops
from skills import reminders


def test_worth_checking():
    assert open_loops.worth_checking("I need to email my teacher tomorrow", [])
    assert open_loops.worth_checking("ugh I gotta finish the physics lab by Friday", [])
    assert open_loops.worth_checking("I'll call mom at 6 pm", [])
    assert not open_loops.worth_checking("remind me to email my teacher tomorrow", [])
    assert not open_loops.worth_checking("do I need to bring anything tomorrow?", [])
    assert not open_loops.worth_checking("I need to email my teacher", [])          # no time
    assert not open_loops.worth_checking("I need to email my teacher tomorrow", ["set_reminder({...}) -> ok"])


def test_parse():
    when = (datetime.now() + timedelta(days=1)).replace(hour=9, minute=0, second=0, microsecond=0)
    got = open_loops.parse('sure: {"task": "email Mr. Lee", "when": "%s"}' % when.isoformat(timespec="minutes"))
    assert got == ("email Mr. Lee", when)
    assert open_loops.parse('{"task": ""}') is None
    assert open_loops.parse('{"task": "x", "when": "2001-01-01T09:00"}') is None
    assert open_loops.parse("nope") is None


def test_handle_sets_reminder_once(monkeypatch):
    monkeypatch.setattr(config, "OPEN_LOOPS", True)
    when = (datetime.now() + timedelta(days=1)).replace(hour=9, minute=0).isoformat(timespec="minutes")
    monkeypatch.setattr(llm, "complete", lambda *a, **k: '{"task": "email your teacher", "when": "%s"}' % when)
    sent = []
    import telegram_bot
    monkeypatch.setattr(telegram_bot, "notify", lambda t: sent.append(t) or True)
    line = open_loops.handle("I need to email my teacher tomorrow")
    assert line.startswith("Reminder set") and sent
    assert any(r["text"] == "email your teacher" for r in reminders._load())
    assert open_loops.handle("I really need to email my teacher tomorrow") == ""   # same task, no 2nd reminder
