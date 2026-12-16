"""Dec 15 log fixes."""
from datetime import datetime, timedelta

from brain import situation


def test_next_event_with_naive_calendar_times_and_aware_now():
    # calendar_events.events_between returns naive local times; situation passed an aware "now"
    local = datetime(2026, 12, 15, 15, 0)
    ev = [(local + timedelta(hours=1), False, local + timedelta(hours=2), "Gym", "")]
    assert situation.next_event(ev, local.astimezone()) == "next event: Gym at 4:00 PM (in 1 h)"
    assert situation.next_event(ev, local) == "next event: Gym at 4:00 PM (in 1 h)"


def test_dead_mic_always_gets_a_fresh_stream():
    import pathlib
    src = pathlib.Path(__file__).resolve().parents[1].joinpath("main.py").read_text(encoding="utf-8")
    assert 'if kind == "mic_dead":' in src
    after = src.split('if kind == "mic_dead":', 1)[1].split("continue", 1)[0]
    assert 'mic_problem("dead", stream, reopen=True)' in after
