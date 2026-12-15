"""Little everyday answers with no model and no internet.

    "Flip a coin"                    "Roll a dice" / "roll two dice" / "roll a d20"
    "Pick a number from 1 to 50"     "Pick pizza or burgers" / "choose between X, Y or Z"
    "How many days until Christmas?" "How long until March 3rd?" / "days till new year"

brain/offline.py calls parse() before any model, so these are instant and free.
"""
import random
import re
from datetime import date

_NUMS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6}
_MONTHS = {m: i + 1 for i, m in enumerate(
    ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
     "november", "december"))}
_MONTHS.update({m[:3]: i for m, i in list(_MONTHS.items())})
_MONTHS["sept"] = 9
# Fixed-date days (month, day, spoken name).
HOLIDAYS = {
    "christmas": (12, 25, "Christmas"), "xmas": (12, 25, "Christmas"),
    "christmas eve": (12, 24, "Christmas Eve"),
    "new year": (1, 1, "New Year's Day"), "new years": (1, 1, "New Year's Day"),
    "new year's": (1, 1, "New Year's Day"), "new years day": (1, 1, "New Year's Day"),
    "new year's day": (1, 1, "New Year's Day"), "new year's eve": (12, 31, "New Year's Eve"),
    "new years eve": (12, 31, "New Year's Eve"),
    "halloween": (10, 31, "Halloween"), "valentine's day": (2, 14, "Valentine's Day"),
    "valentines day": (2, 14, "Valentine's Day"), "valentines": (2, 14, "Valentine's Day"),
    "canada day": (7, 1, "Canada Day"), "boxing day": (12, 26, "Boxing Day"),
}


def _n(word):
    return int(word) if word.isdigit() else _NUMS.get(word, 0)


def coin(rng=random):
    return "Heads." if rng.random() < 0.5 else "Tails."


def dice(count=1, sides=6, rng=random):
    count, sides = max(1, min(10, count)), max(2, min(1000, sides))
    rolls = [rng.randint(1, sides) for _ in range(count)]
    if count == 1:
        return f"You rolled a {rolls[0]}."
    return f"You rolled {', '.join(map(str, rolls[:-1]))} and {rolls[-1]}: {sum(rolls)} in total."


def pick(options, rng=random):
    options = [o.strip() for o in options if o.strip()]
    return f"I pick {rng.choice(options)}." if len(options) > 1 else None


def _target(what, today):
    """(date, name) for 'christmas', 'march 3rd', '3 march', 'the 20th'; None if not a date."""
    what = re.sub(r"^(?:the |next |this )", "", what.strip()).strip()
    if what in HOLIDAYS:
        m, d, name = HOLIDAYS[what]
    else:
        md = (re.fullmatch(r"([a-z]+)\.? (\d{1,2})(?:st|nd|rd|th)?", what)
              or re.fullmatch(r"(\d{1,2})(?:st|nd|rd|th)? (?:of )?([a-z]+)", what))
        nth = re.fullmatch(r"(\d{1,2})(?:st|nd|rd|th)", what)
        if md:
            a, b = md.groups()
            month, day = (a, b) if not a.isdigit() else (b, a)
            if month not in _MONTHS:
                return None
            m, d = _MONTHS[month], int(day)
        elif nth:
            m, d = today.month, int(nth.group(1))
            if d <= today.day:
                m = m % 12 + 1
        else:
            return None
        name = None
    try:
        when = date(today.year, m, d)
        if when < today:
            when = date(today.year + 1, m, d)
    except ValueError:
        return None
    return when, name or when.strftime("%A %d %B").replace(" 0", " ")


def days_until(what, today=None):
    today = today or date.today()
    found = _target(what, today)
    if not found:
        return None
    when, name = found
    n = (when - today).days
    on = when.strftime("%A %d %B").replace(" 0", " ")
    if n == 0:
        return f"{name} is today!" if name != on else "That's today."
    if n == 1:
        return f"{name} is tomorrow." if name != on else "That's tomorrow."
    weeks = f", about {round(n / 7)} weeks" if n >= 14 else ""
    return f"{n} days until {name} ({on}){weeks}." if name != on else f"{n} days until {on}{weeks}."


def parse(t, rng=random, today=None):
    """("say", reply) for one of these, else None. t is lower-case, cleaned."""
    if re.fullmatch(r"(?:flip|toss) (?:a |the )?coin(?: for me)?|heads or tails", t):
        return "say", coin(rng)
    m = re.fullmatch(r"roll (?:me )?(a|an|one|two|three|four|five|six|\d+)? ?(?:dice|die|d(\d+)s?)"
                     r"(?: for me)?|roll (?:me )?(a|an|one|two|three|four|five|six|\d+)? ?d(\d+)", t)
    if m:
        count = _n(m.group(1) or m.group(3) or "a")
        sides = int(m.group(2) or m.group(4) or 6)
        return "say", dice(count or 1, sides, rng)
    m = re.fullmatch(r"(?:pick|choose|give me|say) (?:me )?a (?:random )?number (?:from|between) (-?\d+) (?:to|and) (-?\d+)", t)
    if m:
        lo, hi = sorted((int(m.group(1)), int(m.group(2))))
        return "say", f"{rng.randint(lo, hi)}."
    m = re.fullmatch(r"(?:pick|choose|decide)(?: for me)?(?: between| one of)? (.+?) or (.+)", t)
    if m and len(m.group(0)) < 140:
        options = re.split(r",\s*|\s+or\s+", m.group(1)) + [m.group(2)]
        said = pick(options, rng)
        if said:
            return "say", said
    m = re.fullmatch(r"(?:how many (?:days|sleeps) (?:until|till|til|to|before)|how long (?:until|till|til|to)|"
                     r"days (?:until|till|til|to)|countdown to) (.+)", t)
    if m:
        said = days_until(m.group(1), today)
        if said:
            return "say", said
    return None
