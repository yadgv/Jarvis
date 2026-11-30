from datetime import date, datetime, timedelta

import pytest

import config
from brain import offline
from skills import habits


@pytest.fixture(autouse=True)
def mem(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "MEMORY_DIR", str(tmp_path))


def test_check_in_and_streak():
    habits.add_habit({"name": "workout"})
    y = (date.today() - timedelta(days=1)).isoformat()
    habits.check_in({"name": "workout", "day": y})
    assert "2 days in a row" in habits.check_in({"name": "my workout"})
    assert "workout: done today, streak 2" in habits.habit_status()


def test_streak_math():
    t = date(2026, 11, 30)
    days = {"2026-11-29": True, "2026-11-28": True, "2026-11-26": True, "2026-11-25": True, "2026-11-24": True}
    assert habits.streak(days, t) == 2  # today not logged yet: counts to yesterday
    assert habits.best_streak(days) == 3


def test_goals():
    assert "New goal" in habits.add_goal({"name": "read 3 books"})
    assert "1 of 3 books" in habits.goal_progress({"name": "read 3 books"})
    assert "Goal reached" in habits.goal_progress({"name": "books", "amount": 2})


def test_offline_phrases():
    cmd = offline._command
    assert cmd("track a habit called meditate") == ("add_habit", {"name": "meditate"})
    habits.add_habit({"name": "meditate"})
    assert cmd("i did my meditate") == ("habit_check_in", {"name": "meditate", "done": True})
    assert cmd("skipped meditate yesterday") == ("habit_check_in", {"name": "meditate", "done": False,
                                                                     "day": "yesterday"})
    assert cmd("i did the dishes") is None  # not a tracked habit: left to the model
    assert cmd("how are my habits")[0] == "habit_status"
    assert cmd("weekly recap")[0] == "weekly_recap"
    assert cmd("new goal read 12 books") == ("add_goal", {"name": "read 12 books"})
    assert cmd("add 2 to read 12 books") is None  # no such goal yet: left to the model
    habits.add_goal({"name": "read 12 books"})
    assert cmd("add 2 to read 12 books") == ("goal_progress", {"name": "read 12 books", "amount": 2.0})
    assert "Logged meditate" in offline.quick("I did my meditate")[0]


def test_evening_checkin_and_recap(monkeypatch):
    monkeypatch.setattr(config, "HABIT_CHECKIN_TIME", "21:00")
    monkeypatch.setattr(config, "HABIT_RECAP_DAY", "sunday")
    habits.add_habit({"name": "workout"})
    habits.add_habit({"name": "read"})
    habits.check_in({"name": "workout"})
    sunday = datetime.combine(date.today(), datetime.min.time())
    sunday += timedelta(days=(6 - sunday.weekday()) % 7)
    assert habits.due_prompts(sunday.replace(hour=20)) == []
    said = habits.due_prompts(sunday.replace(hour=21, minute=5))
    if sunday.date() == date.today():
        assert said[0] == "Sir, habit check-in. Did you read today?"
    assert said[-1].startswith("This week:")
    assert habits.due_prompts(sunday.replace(hour=22)) == []  # once a day
