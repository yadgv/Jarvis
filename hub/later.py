"""Things at a set time, with no brain: "turn the lights off in 2 hours", "lights off at 11 pm",
"remind me at 7:30 pm to call mom", "wake me at 7", "set an alarm for 6:45 tomorrow".

Dec 16 (wave 4): the hub used to set a plain timer for "lights off in 5 hours" and then say the light
would switch off, which it never did. Now the light part is scheduled for real. Python 3.8, stdlib only.
"""
import re
from datetime import datetime, timedelta

_AT = re.compile(r"\b(?:at|for|by)\s+(\d{1,2})(?::(\d{2})|\s+(\d{2}))?\s*(a\.?\s?m\.?|p\.?\s?m\.?|o'?clock)?(?=\s|$)")
_NAMED = {"noon": 12, "midday": 12, "midnight": 0}
_IN = re.compile(r"\bin\s+(?:an?|one|\d+|two|three|four|five|six|seven|eight|nine|ten|fifteen|twenty|thirty|"
                 r"forty(?: five)?|fifty|sixty|ninety|half an)\s*(?:and a half\s+)?(?:seconds?|minutes?|hours?|"
                 r"mins?|hrs?)?(?:\s+and\s+\S+\s+(?:seconds?|minutes?))?\b|\bhalf an hour\b")
_DAYWORDS = re.compile(r"\b(?:tonight|this evening|tomorrow(?: morning| night| evening)?|in the morning)\b")


def clock(t, now):
    """The next time named in t ("at 11 pm", "at 7:30", "at noon", "tomorrow at 7"), or None.
    With no am/pm the next of h or h+12 counts (like a person would), except mornings say am."""
    t = (t or "").lower()
    hour = minute = None
    named = re.search(r"\b(?:at\s+)?(noon|midday|midnight)\b", t)
    m = _AT.search(t)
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
        else:
            options = [now.replace(hour=h % 24, minute=minute, second=0, microsecond=0) for h in (hour, hour + 12)]
            future = [o for o in options if o > now]
            if future and "tomorrow" not in t:
                return min(future)
    at = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if "tomorrow" in t and at.date() == now.date():
        at += timedelta(days=1)
    elif at <= now:
        at += timedelta(days=1)
    return at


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
    secs = duration(t)
    if secs:
        return now + timedelta(seconds=secs)
    return clock(t, now)


def say_at(at, now):
    """'11:13 PM' today, 'tomorrow at 7:00 AM' after midnight."""
    s = at.strftime("%I:%M %p").lstrip("0")
    return s if at.date() == now.date() else "tomorrow at " + s


ALARM = re.compile(r"^(?:please )?(?:wake me(?: up)?|set (?:an |my |the )?alarm|alarm)\b")
REMIND_AT = re.compile(r"^(?:please )?remind me (?:at|tonight|tomorrow|this evening|in the morning|by)\b")


def is_alarm(t):
    return bool(ALARM.match(t or ""))


def is_remind_at(t):
    return bool(REMIND_AT.match(t or ""))
