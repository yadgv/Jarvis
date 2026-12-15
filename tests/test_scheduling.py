"""Sensible times + travel time (scheduling.py) and how the PC and hub use them."""
from datetime import date, datetime

import pytest

import scheduling

KEYS = {"HOME_ADDRESS": "1 Home Rd, Courtice", "SCHOOL_ADDRESS": "Ontario Tech, Oshawa",
        "PLACES": "Gym=GoodLife, Bowmanville; Grandma = 12 Oak Ave, Oshawa"}
MON = date(2026, 12, 14)
TRIPS = {("1 Home Rd, Courtice", "GoodLife, Bowmanville"): 15, ("GoodLife, Bowmanville", "1 Home Rd, Courtice"): 15,
         ("Ontario Tech, Oshawa", "GoodLife, Bowmanville"): 25, ("GoodLife, Bowmanville", "Ontario Tech, Oshawa"): 25,
         ("1 Home Rd, Courtice", "Ontario Tech, Oshawa"): 20, ("Ontario Tech, Oshawa", "1 Home Rd, Courtice"): 20}


def trip(a, b):
    return TRIPS.get((a, b), 0)


def ev(title, h, m, minutes, where=""):
    s = datetime(2026, 12, 14, h, m)
    from datetime import timedelta
    return {"start": s, "end": s + timedelta(minutes=minutes), "title": title, "all_day": False, "where": where}


def test_places_and_aliases():
    p = scheduling.places(KEYS)
    assert p["gym"] == "GoodLife, Bowmanville" and p["grandma"] == "12 Oak Ave, Oshawa" and p["school"]
    assert scheduling.place_of("Gym", "", KEYS) == "GoodLife, Bowmanville"
    assert scheduling.place_of("Chemistry lecture", "", KEYS) == "Ontario Tech, Oshawa"
    assert scheduling.place_of("Dinner", "Grandma", KEYS) == "12 Oak Ave, Oshawa"
    assert scheduling.place_of("Call", "https://zoom.us/j/1", KEYS) == ""
    assert scheduling.place_of("Dentist", "5 King St", KEYS) == "5 King St"
    assert scheduling.place_of("Read a book", "", KEYS) == ""


def test_home_defaults_to_home_city():
    assert scheduling.places({})["home"]


def test_sensible_hours(monkeypatch):
    assert "too early" in scheduling.sensible(datetime(2026, 12, 14, 2), datetime(2026, 12, 14, 3), KEYS)
    assert "after" in scheduling.sensible(datetime(2026, 12, 14, 21, 30), datetime(2026, 12, 14, 22, 30), KEYS)
    assert scheduling.sensible(datetime(2026, 12, 14, 9), datetime(2026, 12, 14, 10), KEYS) == ""
    sat = datetime(2026, 12, 19, 9)
    assert "too early" in scheduling.sensible(sat, sat.replace(hour=10), KEYS)  # weekends start at 10
    k = dict(KEYS, SCHEDULE_HOURS="07:30-23:00")
    assert scheduling.sensible(datetime(2026, 12, 14, 7, 30), datetime(2026, 12, 14, 8), k) == ""


def test_find_slot_keeps_buffers_prayers_and_travel():
    events = [ev("Chemistry lecture", 14, 0, 120)]  # at school until 4 PM
    # Gym after school: 25 min drive + 10 min buffer after 4 PM -> 4:45 (15-min steps)
    slot = scheduling.find_slot(events, MON, 60, KEYS, place="GoodLife, Bowmanville", earliest=datetime(2026, 12, 14, 16),
                                travel=trip)
    assert slot == datetime(2026, 12, 14, 16, 45)
    # Asr at 4:50 stays free
    slot = scheduling.find_slot(events, MON, 60, KEYS, place="GoodLife, Bowmanville", earliest=datetime(2026, 12, 14, 16),
                                travel=trip, extra_busy=scheduling.prayer_blocks({"Asr": "16:50"}, MON))
    assert slot >= datetime(2026, 12, 14, 17, 15)
    # nothing at home has no travel: right after the buffer
    assert scheduling.find_slot(events, MON, 30, KEYS, earliest=datetime(2026, 12, 14, 16),
                                travel=trip) == datetime(2026, 12, 14, 16, 15)
    # never at night: a full evening -> None
    late = [ev("Shift", 16, 0, 360)]
    assert scheduling.find_slot(late, MON, 60, KEYS, earliest=datetime(2026, 12, 14, 16), travel=trip) is None


def test_find_slot_leaves_room_to_get_to_the_next_thing():
    events = [ev("Chemistry lecture", 10, 0, 60)]
    slot = scheduling.find_slot(events, MON, 60, KEYS, place="GoodLife, Bowmanville", travel=trip)
    # 8 AM gym would end 9; 25 min to school + 10 buffer = 9:35 > 10? no, fits: 8:00-9:00 then drive
    assert slot == datetime(2026, 12, 14, 8, 0)
    tight = [ev("Chemistry lecture", 9, 15, 60)]
    slot = scheduling.find_slot(tight, MON, 60, KEYS, place="GoodLife, Bowmanville", travel=trip)
    assert slot > datetime(2026, 12, 14, 10, 15)


def test_plan_trip_from_the_last_place_and_clash():
    events = [ev("Chemistry lecture", 14, 0, 120)]
    mins, origin, leave, clash = scheduling.plan_trip(datetime(2026, 12, 14, 16, 15), "GoodLife, Bowmanville",
                                                      events, KEYS, travel=trip)
    assert (mins, origin, leave) == (25, "school", datetime(2026, 12, 14, 15, 50)) and clash == "Chemistry lecture"
    mins, origin, _, clash = scheduling.plan_trip(datetime(2026, 12, 14, 9), "GoodLife, Bowmanville", [], KEYS,
                                                  travel=trip)
    assert (mins, origin, clash) == (15, "home", "")
    assert scheduling.plan_trip(datetime(2026, 12, 14, 9), "", [], KEYS)[0] == 0


def test_travel_minutes_uses_osrm_and_caches(tmp_path, monkeypatch):
    import config
    from types import SimpleNamespace as NS
    monkeypatch.setattr(config, "MEMORY_DIR", str(tmp_path))
    monkeypatch.setattr(scheduling, "_cache", None)
    calls = []

    def get(url, params=None, **kw):
        calls.append(url)
        if "nominatim" in url:
            return NS(json=lambda: [{"lat": "43.9", "lon": "-78.8"}] if "Home" in params["q"]
                      else [{"lat": "43.95", "lon": "-78.7"}])
        return NS(json=lambda: {"routes": [{"duration": 600}]})
    assert scheduling.travel_minutes("1 Home Rd", "Gym St", {}, get=get) == 20  # 10 min * 1.2 + 4 -> 20
    assert scheduling.travel_minutes("1 Home Rd", "Gym St", {}, get=get) == 20
    assert len(calls) == 3 and (tmp_path / "places_cache.json").exists()

    def down(url, params=None, **kw):
        if "nominatim" in url:
            return get(url, params)
        raise OSError("router down")
    monkeypatch.setattr(scheduling, "_cache", None)
    (tmp_path / "places_cache.json").unlink()
    assert scheduling.travel_minutes("1 Home Rd", "Gym St", {}, get=down) > 0  # straight-line guess


def test_unknown_address_means_no_travel(monkeypatch):
    monkeypatch.setattr(scheduling, "geocode", lambda a, get=None: None)
    assert scheduling.travel_minutes("x", "y", {}) == 0


# ---------------------------------------------------------------- PC: add_calendar_event

@pytest.fixture
def pc(monkeypatch):
    import config
    from skills import icloud_calendar as ic
    monkeypatch.setattr(config, "ICLOUD_USERNAME", "z@icloud.com")
    monkeypatch.setattr(config, "ICLOUD_APP_PASSWORD", "p")
    for k, v in KEYS.items():
        monkeypatch.setenv(k, v)
    puts = []
    monkeypatch.setattr(ic, "_put", lambda title, start, end, all_day, loc, cal: puts.append(
        (title, start.replace(tzinfo=None) if not all_day else start, loc)) or "Home")
    monkeypatch.setattr(ic, "_now", lambda: datetime(2026, 12, 14, 8))
    monkeypatch.setattr(ic, "_day_events", lambda day: [ev("Chemistry lecture", 14, 0, 120)])
    monkeypatch.setattr(scheduling, "travel_minutes", lambda a, b, keys=None, get=None: trip(a, b))
    return ic, puts


def test_pc_picks_a_time_and_adds_travel(pc):
    ic, puts = pc
    out = ic.add_event({"title": "Gym", "start": "2026-12-14", "find_time": True, "earliest": "16:00"})
    assert puts[0][:2] == ("Gym", datetime(2026, 12, 14, 16, 45)) and puts[0][2] == "GoodLife, Bowmanville"
    assert puts[1][:2] == ("Travel to Gym", datetime(2026, 12, 14, 16, 20))
    assert "4:45 PM" in out and "Leave by 4:20 PM (25 min from school)" in out


def test_pc_moves_a_night_time_it_wasnt_told(pc):
    ic, puts = pc
    out = ic.add_event({"title": "Study", "start": "2026-12-14T02:00"})
    assert "too early" in out and puts[0][1] == datetime(2026, 12, 14, 8, 30)  # now + 30 min
    puts.clear()
    out = ic.add_event({"title": "Flight", "start": "2026-12-14T02:00", "exact_time": True})
    assert puts[0][1] == datetime(2026, 12, 14, 2, 0) and "too early" not in out


def test_pc_no_travel_block_when_off(pc, monkeypatch):
    ic, puts = pc
    monkeypatch.setenv("TRAVEL_BLOCKS", "0")
    out = ic.add_event({"title": "Gym", "start": "2026-12-14T18:00", "exact_time": True})
    assert len(puts) == 1 and "Leave by" in out


# ---------------------------------------------------------------- hub: autonomy travel + undo + night guard

def test_hub_adds_travel_block_and_undo_removes_both(tmp_path, monkeypatch):
    import sys
    import os
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "hub"))
    import autonomy
    monkeypatch.setattr(scheduling, "travel_minutes", lambda a, b, keys=None, get=None: trip(a, b))
    added, deleted = [], []
    cal = autonomy.CalendarAuto(str(tmp_path), type("L", (), {"add": lambda *a, **k: None})(), lambda: dict(KEYS),
                                lambda k, now: [], lambda k, s, m, t, uid=None: added.append((t, s, uid)),
                                lambda k, uid: deleted.append(uid), lambda m: None)
    data = cal.state.load()
    said = cal._add(data, dict(KEYS), datetime(2026, 12, 14, 18), 60, "Gym", "test", [])
    cal.state.save(data)
    assert said == "Gym, leave by 5:45 PM"
    assert [a[0] for a in added] == ["Hikari: Gym", "Hikari: Travel to Gym"]
    cal.undo()
    assert set(deleted) == {added[0][2], added[1][2]}


def test_hub_skips_email_event_with_no_real_time(tmp_path):
    import sys
    import os
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "hub"))
    import autonomy
    added = []
    now = datetime(2026, 12, 14, 9)
    cal = autonomy.CalendarAuto(str(tmp_path), type("L", (), {"add": lambda *a, **k: None})(), dict,
                                lambda k, now: [], lambda k, s, m, t, uid=None: added.append((t, s)),
                                lambda k, uid: None, lambda m: None,
                                groq=lambda k, sys_, user, max_tokens=0: "1|event|2026-12-16|00:00|60|Open house")
    assert cal.from_emails([("school@x.ca", "Open house", "Wed")], now=now) == [] and not added
