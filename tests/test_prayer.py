from datetime import date, datetime

import pytest
import requests

import config
from skills import prayer, timers


@pytest.fixture
def said(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "MEMORY_DIR", str(tmp_path))
    out = []
    monkeypatch.setattr(timers, "announce", out.append)
    return out


class _Resp:
    def __init__(self, timings):
        self._t = timings

    def raise_for_status(self):
        pass

    def json(self):
        return {"data": {"timings": self._t}}


def _fake_get(urls):
    def get(url, params=None, timeout=None):
        urls.append((url, params))
        return _Resp({"Fajr": "06:10 (EST)", "Sunrise": "07:30", "Dhuhr": "12:05", "Asr": "14:20",
                      "Maghrib": "16:40", "Isha": "18:05"})
    return get


def test_fetch_saves_a_week(said, monkeypatch):
    urls = []
    monkeypatch.setattr(requests, "get", _fake_get(urls))
    assert prayer.fetch(date(2026, 11, 30)) == prayer.DAYS_AHEAD
    data = prayer._load()
    assert data["days"]["2026-11-30"] == {"Fajr": "06:10", "Dhuhr": "12:05", "Asr": "14:20",
                                          "Maghrib": "16:40", "Isha": "18:05"}
    assert "2026-12-07" in data["days"]
    assert urls[0][1]["method"] == 2 and "30-11-2026" in urls[0][0]
    assert not prayer.needs_refresh(now=datetime(2026, 11, 30, 12))  # fixed date: with today's it failed after Dec 6


def test_needs_refresh_when_empty_or_old(said):
    assert prayer.needs_refresh()
    prayer._save({"fetched": "2026-11-01T10:00", "days": {"2026-12-30": {}}})
    assert prayer.needs_refresh(datetime(2026, 11, 30, 10))


def test_reminds_once_before_prayer(said):
    prayer._save({"fetched": "2026-11-30T09:00", "days": {"2026-11-30": {"Dhuhr": "12:05", "Asr": "14:20"}}})
    assert prayer.check(datetime(2026, 11, 30, 11, 50)) == 0
    assert prayer.check(datetime(2026, 11, 30, 11, 55)) == 1
    assert said == ["Sir, Dhuhr is in 10 minutes, at 12:05 PM."]
    assert prayer.check(datetime(2026, 11, 30, 11, 56)) == 0  # not twice


def test_skips_long_missed_and_respects_off(said):
    prayer._save({"fetched": "2026-11-30T09:00", "days": {"2026-11-30": {"Dhuhr": "12:05"}}})
    assert prayer.check(datetime(2026, 11, 30, 13, 0)) == 0
    prayer.set_prayer_reminders({"on": False})
    prayer._save({**prayer._load(), "said": []})
    assert prayer.check(datetime(2026, 11, 30, 11, 55)) == 0
    assert said == []


def test_settings_change_method_forces_refetch(said):
    prayer._save({"fetched": datetime.now().isoformat(timespec="minutes"),
                  "days": {date.today().isoformat(): {"Fajr": "06:00"}, "2099-01-01": {}}})
    assert "5 minutes" in prayer.set_prayer_reminders({"minutes_before": 5, "method": 3})
    assert prayer.needs_refresh()


def test_get_prayer_times_from_cache(said):
    prayer._save({"days": {"2026-11-30": {"Fajr": "06:10", "Isha": "18:05"}}})
    out = prayer.get_prayer_times({"date": "2026-11-30"})
    assert "Fajr 6:10 AM" in out and "Isha 6:05 PM" in out
