"""Calendar answers on the hub with no model: "what's on my calendar tomorrow", "when is my next event",
"am I free Wednesday afternoon", "what do I have this weekend".

Dec 22: these took 8-14 s (iCloud's five calendars, read again for every question, then the chat brain).
Now they're answered from a copy the hub keeps fresh. Only plain questions; anything else goes to the
brain as before. Python 3.8, stdlib only. Events: nano_hub.week_events() dicts.
"""
import re
from datetime import datetime, timedelta

DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
_DAY = r"(?:today|tonight|tomorrow|this week|the week|next week|this weekend|the weekend|(?:on |this )?(?:" + "|".join(DAYS) + r"))"
_PART = r"(?: ?(?:in the |this )?(?:morning|afternoon|evening|night))?"
_END = r"(?: (?:on |for |this )?" + _DAY + _PART + r"|" + r" (?:this )(?:morning|afternoon|evening))?(?: please)?$"
NEXT = re.compile(r"^(?:what(?:'s| is)|when(?:'s| is)) (?:my )?next (?:event|meeting|appointment|thing|class)"
                  r"(?: (?:on|in) my calendar)?(?: please)?$|^what(?:'s| is) next on my (?:calendar|schedule)$")
LIST = re.compile(r"^(?:what(?:'s| is)(?: there)? on my (?:calendar|schedule|agenda)|(?:check|read|show(?: me)?) my "
                  r"(?:calendar|schedule|agenda)|what(?:'s| is) my (?:schedule|agenda|day|week)(?: look(?:ing)? like)?|"
                  r"what (?:do i have|have i got)(?: (?:going on|on|planned|scheduled))?|"
                  r"do i have (?:anything|any (?:events|plans|meetings|classes))(?: (?:going on|on|planned|scheduled))?|"
                  r"(?:any|what) (?:events|plans)(?: do i have)?)" + _END)
FREE = re.compile(r"^(?:am i (?:free|busy)|do i have (?:time|free time))" + _END)
_HOURS = {"morning": (6, 12), "afternoon": (12, 18), "evening": (17, 24), "night": (18, 24)}


def wants(t):
    """"next" / "list" / "free" for a plain calendar question, else None. A day is needed for "what do I have"."""
    t = (t or "").strip()
    if NEXT.match(t):
        return "next"
    if FREE.match(t):
        return "free"
    if LIST.match(t) and (re.search(r"calendar|schedule|agenda|my day|my week", t) or re.search(_DAY + r"|\bthis (?:morning|afternoon|evening)", t)):
        return "list"
    return None


def span(t, now):
    """(start, end, how to say it) of the time he asked about; default today."""
    day0 = now.replace(hour=0, minute=0, second=0, microsecond=0)
    part = next((p for p in _HOURS if re.search(r"\b" + p + r"\b", t)), "night" if "tonight" in t else None)
    if "next week" in t:
        start = day0 + timedelta(days=7 - now.weekday())
        return start, start + timedelta(days=7), "next week"
    if "weekend" in t:
        start = day0 if now.weekday() == 6 else day0 + timedelta(days=(5 - now.weekday()) % 7)
        return start, start + timedelta(days=7 - start.weekday()), "this weekend"
    if "week" in t:
        return now, day0 + timedelta(days=7), "in the next week"
    m = re.search(r"\b(" + "|".join(DAYS) + r")\b", t)
    if "tomorrow" in t:
        day, said = day0 + timedelta(days=1), "tomorrow"
    elif m:
        day = day0 + timedelta(days=(DAYS.index(m.group(1)) - now.weekday()) % 7)
        said = "today" if day == day0 else m.group(1).capitalize()
    else:
        day, said = day0, "today"
    if not part:
        return (max(now, day) if day == day0 else day), day + timedelta(days=1), said
    a, b = _HOURS[part]
    said = ("tonight" if part == "night" else "this " + part) if said == "today" else said + " " + part
    return max(day + timedelta(hours=a), now) if day == day0 else day + timedelta(hours=a), day + timedelta(hours=b), said


def _clock(dt):
    return dt.strftime("%I:%M %p" if dt.minute else "%I %p").lstrip("0")


def _day(dt, now):
    ahead = (dt.date() - now.date()).days
    return "today" if ahead == 0 else "tomorrow" if ahead == 1 else dt.strftime("%A")


def _say(e):
    return e["title"] + (" all day" if e["all_day"] else " at " + _clock(e["start"]))


def answer(t, events, now=None):
    """The spoken answer from his events (sorted), or None if it needs the brain (next week isn't loaded...)."""
    kind = wants(t)
    if not kind:
        return None
    now = now or datetime.now()
    if kind == "next":
        nxt = next((e for e in events if not e["all_day"] and e["start"] > now), None)
        if not nxt:
            return "Nothing coming up in the next week, sir."
        return "{} {} at {}, sir.".format(nxt["title"], _day(nxt["start"], now), _clock(nxt["start"]))
    start, end, said = span(t, now)
    if end > now.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=8):
        return None  # past what's loaded
    hits = [e for e in events if e["start"] < end and e["end"] > start or
            (e["all_day"] and start.date() <= e["start"].date() and e["start"] < end)]
    if kind == "free":
        busy = [e for e in hits if not e["all_day"]]
        if not busy:
            note = " It's {}, though.".format(hits[0]["title"]) if hits else ""
            return "Yes sir, you're free {}.{}".format(said, note)
        return "Not entirely, sir. {} you have {}.".format(said[0].upper() + said[1:], _join([
            "{} from {} to {}".format(e["title"], _clock(e["start"]), _clock(e["end"])) for e in busy[:4]]))
    if not hits:
        return "Nothing on your calendar {}, sir.".format(said)
    if (end - start) <= timedelta(days=1):
        return "{} you have {}, sir.".format(said[0].upper() + said[1:], _join([_say(e) for e in hits[:6]]))
    return "{}, sir: {}.".format(said[0].upper() + said[1:], _join(
        ["{} {}".format(_day(e["start"], now), _say(e)) for e in hits[:6]]))


def _join(parts):
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]
