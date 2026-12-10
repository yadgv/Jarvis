"""Goals (skills/goals.py) and free-time finder (skills/calendar_events.py)."""
from datetime import date, datetime

from brain import llm
from skills import calendar_events, goals


def test_goal_plan_steps_and_check_in(monkeypatch):
    monkeypatch.setattr(llm, "complete", lambda *a, **k: '["Update resume", "Apply to 5 jobs", "Prep interviews"]')
    told = []
    monkeypatch.setattr(goals, "_tell", told.append)
    out = goals.set_goal({"goal": "get a summer internship", "by": "April"})
    assert "1. Update resume" in out
    assert goals.check_in(now=1) == [] and told == []
    said = goals.check_in(now=10 ** 11)
    assert "Next step: Update resume" in said[0] and told == said
    assert "Next: Apply to 5 jobs" in goals.goal_step_done({"words": "resume"})
    assert "1/3 steps done" in goals.list_goals()
    goals.goal_step_done({"words": "internship"})
    assert "whole goal done" in goals.goal_step_done({"words": "internship"})
    assert goals.list_goals() == "No open goals."


def test_goal_planning_failure_still_sets_goal(monkeypatch):
    def broken(*a, **k):
        raise RuntimeError("offline")
    monkeypatch.setattr(llm, "complete", broken)
    assert "Goal set" in goals.set_goal({"goal": "learn guitar"})
    assert "Dropped" in goals.drop_goal({"words": "guitar"})


def test_free_slots_skip_busy_and_all_day():
    day = date(2026, 12, 11)
    ev = [(datetime(2026, 12, 11, 10), False, datetime(2026, 12, 11, 12), "Class", ""),
          (datetime(2026, 12, 11, 0), True, datetime(2026, 12, 12, 0), "Holiday", ""),
          (datetime(2026, 12, 11, 13), False, datetime(2026, 12, 11, 13, 30), "Call", "")]
    slots = calendar_events.free_slots(ev, day, 60, 9, 18)
    assert [(b.hour, f.hour) for b, f in slots] == [(9, 10), (12, 13), (13, 18)]
    assert calendar_events.free_slots(ev, day, 90, 9, 18) == [(datetime(2026, 12, 11, 13, 30),
                                                                datetime(2026, 12, 11, 18))]
