"""Things at a set time, with no brain: "turn the lights off in 2 hours", "lights off at 11 pm",
"remind me at 7:30 pm to call mom", "wake me at 7", "set an alarm for 6:45 tomorrow".

Dec 16 (wave 4): the hub used to set a plain timer for "lights off in 5 hours" and then say the light
would switch off, which it never did. Now the light part is scheduled for real. Python 3.8, stdlib only.
"""
import re
from datetime import datetime, timedelta

_AT = re.compile(r"\b(?:at|for|by)\s+(\d{1,2})(?::(\d{2})|\s+(\d{2}))?\s*(a\.?\s?m\.?|p\.?\s?m\.?|o'?clock)?(?=\s|$)")
_AT_REMIND = re.compile(r"\b(?:at|by)\s+(\d{1,2})(?::(\d{2})|\s+(\d{2}))?\s*(a\.?\s?m\.?|p\.?\s?m\.?|o'?clock)?(?=\s|$)")
DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
_DAY = re.compile(r"\b(?:on |this |next )?(" + "|".join(DAYS) + r")(s)?\b")
_NAMED = {"noon": 12, "midday": 12, "midnight": 0}
_IN = re.compile(r"\bin\s+(?:an?|one|\d+|two|three|four|five|six|seven|eight|nine|ten|fifteen|twenty|thirty|"
                 r"forty(?: five)?|fifty|sixty|ninety|half an)\s*(?:and a half\s+)?(?:seconds?|minutes?|hours?|"
                 r"mins?|hrs?)?(?:\s+and\s+\S+\s+(?:seconds?|minutes?))?\b|\bhalf an hour\b")
_DAYWORDS = re.compile(r"\b(?:tonight|this evening|tomorrow(?: morning| night| evening)?|in the morning)\b")


def repeat(t):
    """Weekdays (0 = Monday) an alarm or reminder comes back on: "every weekday", "every morning",
    "on weekends", "every friday", "mondays". () for a one-off."""
    t = (t or "").lower()
    if re.search(r"\b(?:every|each) (?:day|morning|night|evening|afternoon)\b|\bdaily\b", t):
        return tuple(range(7))
    if re.search(r"\bweekdays?\b|\bschool days?\b", t):
        return (0, 1, 2, 3, 4)
    if re.search(r"\b(?:every|on) weekends?\b", t):
        return (5, 6)
    m = _DAY.search(t)
    if m and (m.group(2) or re.search(r"\b(?:every|each) " + m.group(1), t)):
        return tuple(i for i, d in enumerate(DAYS) if re.search(r"\b" + d, t))
    return ()


def on_days(at, days):
    """at, moved forward to the first of those weekdays."""
    while days and at.weekday() not in days:
        at += timedelta(days=1)
    return at


def clock(t, now):
    """The next time named in t ("at 11 pm", "at 7:30", "at noon", "tomorrow at 7", "friday at 5"), or None.
    With no am/pm the next of h or h+12 counts (like a person would), except mornings say am; on another
    day 1-6 means the afternoon. A reminder with only a day gets a sensible hour (tomorrow = 9 AM)."""
    t = (t or "").lower()
    hour = minute = None
    reminder = t.startswith("remind me")
    named = re.search(r"\b(?:at\s+)?(noon|midday|midnight)\b", t)
    m = (_AT_REMIND if reminder else _AT).search(t)  # "remind me to study for 2 hours": not 2 o'clock
    if not m and "alarm" in t:  # "set a 6 am alarm"
        m = re.search(r"\b(\d{1,2})(?::(\d{2})|\s+(\d{2}))?\s*(a\.?\s?m\.?|p\.?\s?m\.?)?\s+alarm\b", t)
    days = repeat(t)
    day = _DAY.search(t)
    day = DAYS.index(day.group(1)) if day and not days else None
    ampm = ""
    if named:
        hour, minute = _NAMED[named.group(1)], 0
    elif m:
        hour, minute = int(m.group(1)), int(m.group(2) or m.group(3) or 0)
        ampm = re.sub(r"[^apm]", "", m.group(4) or "")
        if hour > 23 or minute > 59 or (ampm and not 1 <= hour <= 12):
            return None
        if not ampm and not re.search(r"\b(?:alarm|wake|remind|lights?|bulb|tonight|tomorrow|morning|evening)\b", t):
            return None  # "at 5" alone in other talk ("set a timer for 5") isn't a clock time
    elif reminder and (days or day is not None or _DAYWORDS.search(t)):
        hour, minute = (20 if re.search(r"\b(?:tonight|night)\b", t) else 18 if "evening" in t else 9), 0
        if not days and day is None and "tomorrow" not in t and now.hour >= hour and "morning" not in t:
            return None  # "tonight" said after 8 PM: no guess
        ampm = "set"
    else:
        return None
    if ampm == "pm" and hour < 12:
        hour += 12
    elif ampm == "am" and hour == 12:
        hour = 0
    elif not ampm and hour <= 12 and not named:
        if re.search(r"\b(?:tonight|evening|night)\b", t) and hour < 12:
            hour += 12
        elif re.search(r"\bmorning\b|\balarm\b|\bwake\b", t):
            hour = 0 if hour == 12 else hour
        elif "tomorrow" in t or day is not None or days:
            hour += 12 if 1 <= hour <= 6 else 0
        else:
            options = [now.replace(hour=h % 24, minute=minute, second=0, microsecond=0) for h in (hour, hour + 12)]
            future = [o for o in options if o > now]
            if future:
                return min(future)
    at = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if day is not None:
        at += timedelta(days=(day - now.weekday()) % 7)
        return at if at > now else at + timedelta(days=7)
    if "tomorrow" in t and at.date() == now.date():
        at += timedelta(days=1)
    elif at <= now:
        at += timedelta(days=1)
    return on_days(at, days)


def strip_time(t):
    """The action without its time words: "turn the lights off in 2 hours" -> "turn the lights off"."""
    t = _IN.sub(" ", t or "")
    t = re.sub(r"\b(?:at\s+)?(?:noon|midday|midnight)\b", " ", t)
    t = _AT.sub(" ", t)
    t = _DAYWORDS.sub(" ", t)
    t = re.sub(r"\b(?:from now|later)\b", " ", t)
    return re.sub(r"\s+", " ", t).strip(" ,.")


def when(t, now, duration):
    """datetime for "in 2 hours" (duration(t) seconds) or "at 11 pm", else None."""
    t = t or ""
    if t.startswith("remind me"):  # "... to study for 2 hours tomorrow": only "in 2 hours" is a delay
        m = _IN.search(t)
        secs = duration(m.group(0)) if m else None
    else:
        secs = duration(t)
    if secs:
        return now + timedelta(seconds=secs)
    return clock(t, now)


def say_at(at, now):
    """'11:13 PM' today, 'tomorrow at 7:00 AM', 'Friday at 5:00 PM' this week."""
    s = at.strftime("%I:%M %p").lstrip("0")
    ahead = (at.date() - now.date()).days
    if ahead <= 0:
        return s
    if ahead == 1:
        return "tomorrow at " + s
    return at.strftime("%A at " if ahead < 7 else "%A %B %d at ") + s


def say_repeat(days):
    """" every day" / " every weekday" / " every Friday" / ""."""
    days = tuple(days or ())
    if not days:
        return ""
    known = {tuple(range(7)): "day", (0, 1, 2, 3, 4): "weekday", (5, 6): "weekend day"}
    return " every " + (known.get(days) or " and ".join(DAYS[d].capitalize() for d in days))


ALARM = re.compile(r"^(?:please )?(?:wake me(?: up)?|set (?:an |my |the |a )?(?:[\w:]+ ){0,3}alarm|alarm)\b")
REMIND = re.compile(r"^(?:please )?remind me (?:at|by|on|in|to|about|that|every|tonight|tomorrow|this|next|"
                    + "|".join(DAYS) + r")\b")
_TIMEWORD = re.compile(r"\b(?:every|each) (?:day|morning|night|evening|afternoon|weekdays?|weekends?)\b|\bdaily\b|"
                       r"\bon week(?:day|end)s\b|\bevery\s*$")


def is_alarm(t):
    return bool(ALARM.match(t or ""))


def is_remind_at(t):
    """A reminder request ("remind me at 7 to ...", "remind me to ... on friday"); when() says if it has a time."""
    return bool(REMIND.match(t or ""))


def remind_what(t):
    """What to remind him of, without the time words: "remind me to call mom tomorrow at 5" -> "call mom"."""
    t = re.sub(r"^(?:please )?remind me\s*", "", t or "")
    t = re.sub(r"\b(?:every|each) (?:" + "|".join(DAYS) + r")s?\b", " ", t)
    t = _TIMEWORD.sub(" ", _DAY.sub(" ", _DAYWORDS.sub(" ", _AT_REMIND.sub(" ", _IN.sub(" ", t)))))
    t = re.sub(r"\b(?:at\s+)?(?:noon|midday|midnight)\b|\bfrom now\b", " ", t)
    t = re.sub(r"\s+", " ", t).strip(" ,.")
    return re.sub(r"^(?:to|that|about)\s+|\s+(?:on|at|every|by)$", "", t).strip()
