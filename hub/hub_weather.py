"""Weather answers on the hub with no model: "is it going to rain tomorrow", "do I need a coat in the morning",
"what's the weather this weekend", "how cold is it", "weather in Toronto on Friday".

Dec 22: these took 8-10 s through the chat brain, which only got two days of forecast, so "this weekend" was
made up. Now one free Open-Meteo call (no key, kept 10 min) covers a week, by the hour. Python 3.8, requests only.
"""
import re
import time
from datetime import datetime, timedelta

import requests

DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
CODES = {0: "clear", 1: "mostly clear", 2: "partly cloudy", 3: "cloudy", 45: "foggy", 48: "freezing fog",
         51: "light drizzle", 53: "drizzle", 55: "heavy drizzle", 56: "freezing drizzle", 57: "freezing drizzle",
         61: "light rain", 63: "rain", 65: "heavy rain", 66: "freezing rain", 67: "freezing rain",
         71: "light snow", 73: "snow", 75: "heavy snow", 77: "snow grains", 80: "light showers", 81: "showers",
         82: "heavy showers", 85: "snow showers", 86: "heavy snow showers", 95: "thunderstorms",
         96: "thunderstorms with hail", 99: "thunderstorms with hail"}
SNOW = {71, 73, 75, 77, 85, 86}
FORECAST = "https://api.open-meteo.com/v1/forecast"
GEOCODE = "https://geocoding-api.open-meteo.com/v1/search"
KEEP = 600.0
_cache = {}   # (lat, lon) -> (time, json)

ASK = re.compile(
    r"^(?:hey |so |and |okay |ok )?(?:(?:tell me|give me|check) )?(?:"
    r"(?:what(?:'s| is| will)?|how(?:'s| is)?) (?:the |it |today's |tomorrow's |tonight's )?(?:weather|forecast|temperature)\b.*|"
    r"(?:the )?(?:weather|forecast|temperature)\b.*|"
    r"(?:is|will|does|did) it (?:going to |gonna |be |still |look like )*(?:rain|snow|raining|snowing|cold|warm|hot|"
    r"freezing|sunny|windy|cloudy|nice)\b.*|"
    r"(?:do|should|will) i (?:need|wear|bring|take) (?:a |an |my )?(?:\w+ )?(?:coat|jacket|umbrella|hoodie|sweater|gloves)\b.*|"
    r"how (?:cold|warm|hot|windy) (?:is it|will it be|is it going to be)\b.*)$")
_NOT = re.compile(r"\b(?:remind|lights?|timer|alarm|yesterday|last (?:week|night|month|year)|average|climate|why|calendar|"
                  r"schedule|play|cpu|hub|nano|oven|inside|room|month)\b")
_PLACE = re.compile(r"\b(?:in|for|at) ((?!the\b|an?\b|my\b|today|tonight|tomorrow|this|next|here|celsius|fahrenheit|"
                    r"\d)[a-z][a-z .'-]+?)(?= (?:today|tonight|tomorrow|this|next|on|right|now|for|at|in the)\b|$)")
_PARTS = {"morning": (6, 12), "afternoon": (12, 18), "evening": (18, 24), "night": (18, 24)}


def fetch(lat, lon, get=None, now=None):
    """Open-Meteo's week for a place (Celsius, local time). Raises when it can't be reached."""
    now = time.time() if now is None else now
    hit = _cache.get((lat, lon))
    if hit and now - hit[0] < KEEP:
        return hit[1]
    r = (get or requests.get)(FORECAST, timeout=6, params={
        "latitude": lat, "longitude": lon, "timezone": "auto", "forecast_days": 8, "wind_speed_unit": "kmh",
        "current": "temperature_2m,apparent_temperature,weather_code,wind_speed_10m",
        "hourly": "temperature_2m,apparent_temperature,precipitation_probability,weather_code",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max"})
    r.raise_for_status()
    data = r.json()
    if len(_cache) > 20:
        _cache.clear()
    _cache[(lat, lon)] = (now, data)
    return data


def place(name, get=None):
    """(lat, lon, name) for a spoken place, or None. Canada wins a tie (London, Ontario is an hour away)."""
    r = (get or requests.get)(GEOCODE, params={"name": name, "count": 1, "language": "en"}, timeout=6)
    r.raise_for_status()
    found = r.json().get("results") or []
    return (found[0]["latitude"], found[0]["longitude"], found[0].get("name") or name.title()) if found else None


def _when(t, now):
    """([dates], part of the day or None, how he'd say it)."""
    today = now.date()
    part = next((p for p in _PARTS if re.search(r"\b" + p + r"\b", t)), None)
    if "tonight" in t:
        part = "night"
    if "weekend" in t:
        ahead = (5 - today.weekday()) % 7 if today.weekday() != 6 else 0
        first = today + timedelta(days=ahead)
        return ([first] if first.weekday() == 6 else [first, first + timedelta(days=1)]), None, "this weekend"
    if re.search(r"\b(?:this|the|next few|coming) (?:week|days)\b|\bweek\b", t):
        return [today + timedelta(days=i) for i in range(6)], None, "this week"
    if "tomorrow" in t:
        return [today + timedelta(days=1)], part, "tomorrow" + (" " + part if part else "")
    m = re.search(r"\b(" + "|".join(DAYS) + r")\b", t)
    if m:
        ahead = (DAYS.index(m.group(1)) - today.weekday()) % 7
        return [today + timedelta(days=ahead)], part, m.group(1).capitalize() + (" " + part if part else "")
    if part:
        said = "tonight" if part == "night" else "this " + part
        if part == "morning" and now.hour >= 12:
            return [today + timedelta(days=1)], part, "tomorrow morning"
        return [today], part, said
    return [today], None, "today"


def _slice(data, day, part, now):
    """{hi, lo, feels, rain, code} over that day (or part of it, from now on)."""
    h = data["hourly"]
    a, b = _PARTS.get(part, (0, 24))
    rows = []
    for i, stamp in enumerate(h["time"]):
        at = datetime.strptime(stamp, "%Y-%m-%dT%H:%M")
        if at.date() == day and a <= at.hour < b and at >= now.replace(minute=0, second=0, microsecond=0):
            rows.append(i)
    if not rows:
        return None

    def col(name):
        return [h[name][i] for i in rows if h[name][i] is not None]
    if not col("temperature_2m"):
        return None
    codes = col("weather_code")
    return {"hi": round(max(col("temperature_2m"))), "lo": round(min(col("temperature_2m"))),
            "feels": round(min(col("apparent_temperature") or col("temperature_2m"))),
            "rain": max(col("precipitation_probability") or [0]),
            "code": max(codes) if codes else 0,
            "wet_at": next((datetime.strptime(h["time"][i], "%Y-%m-%dT%H:%M") for i in rows
                            if (h["precipitation_probability"][i] or 0) >= 50 and (h["weather_code"][i] or 0) >= 51), None)}


def _wet(s):
    """"snow" / "rain" / "" for a slice that will probably be wet."""
    if s["rain"] < 40 or s["code"] < 51:
        return ""
    return "snow" if s["code"] in SNOW else "rain"


def _clock(dt):
    return dt.strftime("%I %p").lstrip("0")


def answer(t, home, now=None, get=None):
    """The spoken answer, or None if this isn't a plain weather question. home = (lat, lon, name)."""
    t = re.sub(r"\s+", " ", t or "").strip()
    if not ASK.match(t) or _NOT.search(t) or len(t.split()) > 14:
        return None
    now = now or datetime.now()
    bare = re.sub(r"\bin the (?:morning|afternoon|evening)\b", " ", t)
    m = _PLACE.search(bare)
    where = ""
    if m and m.group(1).strip().split()[-1] not in DAYS and m.group(1).strip() != home[2].lower():
        found = place(m.group(1).strip(), get)
        if not found:
            return None
        home, where = found, " in " + found[2]
    data = fetch(home[0], home[1], get)
    if where:  # its own clock, not his
        try:
            now = datetime.strptime(data["current"]["time"], "%Y-%m-%dT%H:%M")
        except (KeyError, ValueError):
            pass
    days, part, said = _when(t, now)
    got = [(d, _slice(data, d, part, now)) for d in days]
    got = [(d, s) for d, s in got if s]
    if not got:
        return None
    if len(got) > 1:
        return _several(got, said, where, t)
    s = got[0][1]
    wet, chance = _wet(s), s["rain"]
    start = " from about " + _clock(s["wet_at"]) if wet and s["wet_at"] and s["wet_at"] > now else ""
    c = data.get("current") or {}
    asked_now = said == "today" and not re.search(r"\btoday\b|\bwill\b|\bgoing to\b|\bgonna\b|\bforecast\b", t)
    if re.search(r"\b(?:rain|raining|snow|snowing|umbrella)\b", t):
        thing = "snow" if re.search(r"\bsnow", t) else "rain"
        if re.search(r"\b(?:raining|snowing)\b", t) and asked_now and c:
            falling = c["weather_code"] >= 51
            kind = "snowing" if c["weather_code"] in SNOW else "raining"
            return "{}, {}{} right now, sir.".format("Yes" if falling and kind.startswith(thing) else "No",
                                                     "it's " + kind if falling else "it's dry", where)
        if wet:
            yes = "Yes" if wet == thing else "No {}, but".format(thing)
            return "{}{} {} is likely{} {}{}, {}%, sir.{}".format(
                yes, "," if yes == "Yes" else "", wet, where, said, start, chance,
                " Take an umbrella." if wet == "rain" else "")
        return "No{}, sir. Only a {}% chance{} {}.".format(" umbrella needed" if "umbrella" in t else "", chance, where, said)
    if re.search(r"\b(?:coat|jacket|hoodie|sweater|gloves|wear)\b", t):
        f = s["feels"]
        tip = ("Yes, a warm coat" if f <= 0 else "Yes, a coat" if f <= 8 else "A light jacket is enough" if f <= 16
               else "No, you're fine without one")
        return "{}, sir. It'll feel like {} {}{}.".format(
            tip, _deg(f), said, ", with {} likely{}".format(wet, start) if wet else "")
    if asked_now and c:
        out = "It's {} and {}{}, sir".format(_deg(round(c["temperature_2m"])), CODES.get(c["weather_code"], "unclear"), where)
        if abs(c["apparent_temperature"] - c["temperature_2m"]) >= 3:
            out += ", but feels like {}".format(_deg(round(c["apparent_temperature"])))
        return out + ". " + ("High of {}{}.".format(_deg(s["hi"]), ", with {} likely{}".format(wet, start) if wet else "")
                             if now.hour < 17 else "{} later.".format((wet or "dry").capitalize()))
    return "{}{}: {}, {}, sir{}.".format(said[0].upper() + said[1:], where, CODES.get(s["code"], "mixed"),
                                         _span(s), ". {}% chance of {}{}".format(chance, wet, start) if wet else "")


def _deg(n):
    return "minus {}".format(-n) if n < 0 else "{} degrees".format(n)


def _span(s):
    return _deg(s["hi"]) if s["hi"] - s["lo"] < 2 else "{} to {}".format(
        "minus {}".format(-s["lo"]) if s["lo"] < 0 else s["lo"], _deg(s["hi"]))


def _several(got, said, where, t):
    if re.search(r"\b(?:rain|snow|umbrella)", t) or len(got) > 3:
        wet = [(d, _wet(s)) for d, s in got if _wet(s)]
        his, los = max(s["hi"] for _, s in got), min(s["lo"] for _, s in got)
        temps = " {}.".format(_span({"hi": his, "lo": los}).capitalize())
        if not wet:
            return "It looks dry{} {}, sir.{}".format(where, said, temps)
        if "snow" in t and not any(w == "snow" for _, w in wet):
            return "No snow{} {}, sir, just rain {}.{}".format(where, said, " and ".join(d.strftime("%A") for d, _ in wet), temps)
        return "{}{}, sir: {}.{}".format(said[0].upper() + said[1:], where, ", ".join(
            "{} {}".format(w, d.strftime("%A")) for d, w in wet), temps)
    return "{}, sir.".format(". ".join("{}{}: {}, {}".format(
        d.strftime("%A"), where, CODES.get(s["code"], "mixed"), _span(s)) for d, s in got))


def note(text, home, get=None, now=None):
    """The week's forecast for the chat brain's prompt, when the question mentions the weather but isn't a plain
    one ("should I bike to school tomorrow if it rains"). '' otherwise or on failure."""
    if not re.search(r"\b(weather|temperature|rain|snow|cold|warm|hot|forecast|umbrella|jacket|coat)\b", (text or "").lower()):
        return ""
    try:
        data = fetch(home[0], home[1], get)
        d, c = data["daily"], data["current"]
        days = ["{} {}: {}, {} to {} C, {}% rain/snow".format(
            datetime.strptime(day, "%Y-%m-%d").strftime("%A"), day, CODES.get(d["weather_code"][i], "?"),
            round(d["temperature_2m_min"][i]), round(d["temperature_2m_max"][i]),
            d["precipitation_probability_max"][i]) for i, day in enumerate(d["time"])
            if d["temperature_2m_max"][i] is not None]
        return " Weather in {} (from Open-Meteo; don't guess beyond it). Now {} C, feels {} C, {}. {}.".format(
            home[2], round(c["temperature_2m"]), round(c["apparent_temperature"]), CODES.get(c["weather_code"], "?"),
            "; ".join(days))
    except Exception:  # noqa: BLE001  (offline, odd reply: no weather in the prompt)
        return ""
