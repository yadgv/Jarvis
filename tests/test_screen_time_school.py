"""Wave 3 (Dec 15): screen time per app/site, exam countdown, study stats, evening Canvas heads-up."""
from datetime import date, datetime

import skills
from skills import school, screen_time, study


def _reset():
    screen_time._cache = None


def test_label_prefers_site_and_skips_hikari():
    assert screen_time.label("Lo-fi beats - YouTube - Google Chrome", "chrome.exe") == "YouTube"
    assert screen_time.label("main.py - Visual Studio Code", "Code.exe") == "VS Code"
    assert screen_time.label("Hikari", "python.exe") == ""
    assert screen_time.label("", "LockApp.exe") == ""


def test_totals_and_limit_once():
    _reset()
    now = datetime(2026, 12, 15, 20, 0)
    assert "past your" not in screen_time.screen_limit({"app": "youtube", "minutes": 1})
    assert screen_time.add("YouTube", 30, now) == ""
    line = screen_time.add("YouTube", 30, now)
    assert "past your 1 minute limit" in line
    assert screen_time.add("YouTube", 30, now) == ""          # only once a day
    screen_time.add("VS Code", 600, now)
    t = screen_time.totals("today", now)
    assert t == {"YouTube": 90, "VS Code": 600}
    assert "No more limit" in screen_time.screen_limit({"app": "YouTube", "minutes": 0})


def test_screen_time_answer(monkeypatch):
    _reset()
    screen_time.add("Canvas", 3600)
    screen_time.add("YouTube", 1200)
    assert screen_time.screen_time({"app": "canvas"}) == "1 hour on Canvas today."
    out = screen_time.screen_time({})
    assert out.startswith("Screen time today: 1 hour 20 min in all.") and "Canvas 1 hour" in out


def test_exam_countdown_filters_tests_and_subject():
    now = datetime(2026, 12, 15, 9, 0)
    items = [(datetime(2026, 12, 16, 23, 59), "Lab report 4", "CHEM 101"),
             (datetime(2026, 12, 23, 9, 0), "Midterm 2", "CHEM 101"),
             (datetime(2026, 12, 20, 14, 0), "Quiz 5", "MATH 120")]
    out = school.exam_countdown({}, items=items, now=now)
    assert "Lab report" not in out and "Midterm 2 (CHEM 101) in 8 days, Wed Dec 23 at 9 AM" in out
    only = school.exam_countdown({"subject": "my chem midterm"}, items=items, now=now)
    assert "Quiz 5" not in only and "Midterm 2" in only
    assert school.exam_countdown({"subject": "physics"}, items=items, now=now).startswith("No tests")


def test_study_log_and_stats():
    study.log_study(25, "2026-12-14")
    study.log_study(25, "2026-12-14")
    study.log_study(40, "2026-12-15")
    study.log_study(0.4, "2026-12-15")                          # under a minute isn't logged
    out = school.study_stats({"period": "week"}, today=date(2026, 12, 15))
    assert out.startswith("1 h 30 min of focused study in the last 7 days, on 2 days; best day Monday (50 min)")
    assert school.study_stats({"period": "today"}, today=date(2026, 12, 15)) == "40 min of focused study today."


def test_headsup_only_tomorrow_and_once_a_day(monkeypatch):
    now = datetime(2026, 12, 15, 18, 5)
    items = [(datetime(2026, 12, 16, 23, 59), "Lab report 4", "CHEM 101"),
             (datetime(2026, 12, 20, 14, 0), "Quiz 5", "MATH 120")]
    line = school.headsup(items, now)
    assert "Lab report 4 (CHEM 101) tomorrow at 11:59 PM" in line and "Quiz 5" not in line
    assert school.headsup(items[1:], now) == ""
    assert school.due(now) and not school.due(datetime(2026, 12, 15, 17, 0))
    from skills import canvas, timers
    said = []
    monkeypatch.setattr(canvas, "due_list", lambda days: items)
    monkeypatch.setattr(timers, "announce", said.append)
    assert school.send(now) and said and not school.due(now)


def test_routing_keeps_the_new_tools():
    assert "screen_time" in skills.pick_tools("how long was I on youtube today")
    assert "screen_limit" in skills.pick_tools("limit youtube to an hour a day")
    assert "exam_countdown" in skills.pick_tools("when's my next exam")
    assert "study_stats" in skills.pick_tools("how much did I study this week")


def test_app_reminder_fires_once():
    _reset()
    assert "Next time you open Discord" in screen_time.app_reminder({"app": "discord", "text": "message Sam"})
    assert screen_time.opened("YouTube") == []
    assert screen_time.opened("Discord") == ["message Sam"]
    assert screen_time.opened("Discord") == []
    assert "app_reminder" in skills.pick_tools("next time I open discord remind me to message sam")
