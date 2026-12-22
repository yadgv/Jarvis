"""Dec 20 log: 'what is the weather tomorrow' read today's forecast as tomorrow's."""
import config
import skills
from skills import weather


class _Resp:
    def __init__(self, js):
        self._js = js

    def raise_for_status(self):
        pass

    def json(self):
        return self._js


def test_tomorrow_includes_tomorrow_and_days_are_named(monkeypatch):
    asked = {}

    def get(url, params, timeout):
        asked["days"] = params["forecast_days"]
        n = params["forecast_days"]
        return _Resp({"current": {"temperature_2m": 4, "apparent_temperature": -3, "weather_code": 0,
                                  "wind_speed_10m": 27},
                      "daily": {"time": ["2026-12-20", "2026-12-21"][:n], "weather_code": [0, 71][:n],
                                "temperature_2m_max": [5, 4][:n], "temperature_2m_min": [0, 0][:n],
                                "precipitation_probability_max": [10, 87][:n]}})
    monkeypatch.setattr(weather.requests, "get", get)
    monkeypatch.setattr(config, "HOME_COORDS", (43.9, -78.8), raising=False)
    monkeypatch.setattr(config, "HOME_CITY", "Courtice")
    skills.new_turn("what is the weather tomorrow")
    out = weather.get_weather({"days": 1, "location": ""})
    assert asked["days"] == 2 and "Today (2026-12-20)" in out and "Tomorrow (2026-12-21)" in out
    skills.new_turn("what's the weather")
    weather.get_weather({"days": 1})
    assert asked["days"] == 1
