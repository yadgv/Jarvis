"""The Lock-in app's phrases, by fixed rules and no model. Shared by the room hub and PC Hikari.

read(text, goals) says what he means, or None ("not for the Lock-in app"):
  {"ask": "left"}                      "what's left today?"
  {"prayers": ["asr"]}                 "I prayed Asr"; [] = he didn't say which
  {"goal": id, "how": "full"|"tiny"}   "I did my workout", "I did the tiny version of Quran"
  {"goals": [ids]}                     more than one goal fits
  {"sleep": ["23:00", "06:00"]}        "I slept from 11 to 6"; None = no times said
  {"in_app": True}                     a missed prayer, or something from yesterday
goals: [{"id", "name", "tiny"}], from the app. Python 3.8, stdlib only."""
import re

NAMES = {"fajr": r"fajr|fajer|fajir", "dhuhr": r"dhuhr|duhr|zuhr|thuhr|dhuhur|zuhur", "asr": r"asr|asar",
         "maghrib": r"maghrib|magrib|maghreb", "isha": r"isha|ishaa|esha"}
PRAYERS = tuple(NAMES)
_ANY = "|".join(NAMES.values())
_I = r"(?:i|i've|i have|ive)(?: just| already| now)* "
_LEFT = re.compile(r"(?:so )?(?:what's|whats|what is) (?:still )?left(?: for me)?(?: to do)?(?: for)? today|"
                   r"what do i (?:still )?have left(?: to do)?(?: for)? today|"
                   r"(?:how's|hows|how is) my day going(?: so far)?")
_PRAYED = re.compile(_I + r"(?:prayed|(?:did|finished|made|offered)(?= .*\b(?:" + _ANY + r")\b))(?: (.+))?")
_PRAYER_REST = re.compile(r"(?:my |the |today's )*(?:(?:" + _ANY + r")(?: and |, | )?)*(?:prayers?|salah|salat)?"
                          r"(?: (?:at|in|with|on|early|late|together|now|today|yesterday|last night|this morning).*)?")
_MISSED = re.compile(r"i (?:have |just )?(?:missed|skipped|didn't pray|did not pray|haven't prayed|forgot(?: to pray)?|"
                     r"slept through)\b.*\b(?:" + _ANY + r")\b.*")
_DID = re.compile(_I + r"(?:did|done|finished|completed|(read)) (.+)")
_SLEPT = re.compile(r"i (?:slept|was asleep)\b(.*)")
_TIME = r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)?|(midnight)|(noon)"
_FROM_TO = re.compile(r"(?:from |at )?(?:" + _TIME + r")\s*(?:to|until|till|and woke up at|-)\s*(?:" + _TIME + r")\b")
_PAST = re.compile(r"\b(?:yesterday|last night|the other day|(?:on|last) (?:mon|tues|wednes|thurs|fri|satur|sun)day)\b")
_SMALL = set("a an the my some of for in to and or with it min mins minute minutes hour hours page pages block blocks "
             "one two three four five six seven eight nine ten fifteen twenty thirty today now again".split())


def clean(text):
    t = (text or "").lower().replace("’", "'").replace("a.m.", "am").replace("p.m.", "pm")
    t = re.sub(r"[^a-z0-9':,\s-]", " ", t)
    t = re.sub(r"(?<![a-z])'|'(?![a-z])", " ", t)
    t = re.sub(r"\s+", " ", re.sub(r"\s*,\s*", ", ", t)).strip(" ,-")
    t = re.sub(r"^(?:(?:hey|ok|okay|hi)[ ,]+)?(?:hikari|nour|jarvis)\b[ ,]*", "", t)
    t = re.sub(r"[ ,]+(?:hikari|nour|jarvis|sir|please)$", "", t)
    return t.strip(" ,")


def _key(text):
    """The words that tell goals apart: no numbers, no small words, no plural s."""
    out = []
    for w in re.findall(r"[a-z]+", text.lower().replace("'", "")):
        if w not in _SMALL and len(w) > 1:
            out.append(w[:-1] if len(w) > 3 and w.endswith("s") else w)
    return out


def _fits(said, name, spare=1):
    name = _key(name)
    if not said or not name:
        return False
    if set(said) <= set(name):
        return True
    if set(name) <= set(said) and len(set(said) - set(name)) <= spare:
        return True
    a, b = "".join(said).rstrip("s"), "".join(name).rstrip("s")  # "pushups" and "push-ups"
    return len(a) > 3 and a == b


def _goal(verb, rest, goals):
    tiny = re.search(r"\b(?:tiny|small|short) (?:version|one)(?: (?:of|for))?\b", rest)
    if tiny:
        rest = rest.replace(tiny.group(0), " ")
    rest = re.sub(r"\b(?:this morning|this evening|tonight|already|just)\b", " ", _PAST.sub(" ", rest))
    said = _key(rest)
    full = [g["id"] for g in goals if _fits(said, g.get("name") or "")]
    if verb and not full:  # a goal called "Read 10 pages"
        full = [g["id"] for g in goals if _fits([verb] + said, g.get("name") or "")]
    small = [g["id"] for g in goals if _fits(said, g.get("tiny") or "") and g["id"] not in full]
    hits = full or small
    if not hits:
        return None
    if len(hits) > 1:
        return {"goals": hits}
    return {"goal": hits[0], "how": "full" if full and not tiny else "tiny"}


def _hhmm(hour, minute, half, midnight, noon, end):
    if midnight or noon:
        return "00:00" if midnight else "12:00"
    h, m = int(hour), int(minute or 0)
    if m > 59 or h > (12 if half else 23):
        return None
    if half:
        h = h % 12 + (12 if half == "pm" else 0)
    elif not end and h == 12:
        h = 0
    elif not end and 7 <= h <= 11:
        h += 12
    return "{:02d}:{:02d}".format(h, m)


def _sleep(rest):
    m = _FROM_TO.search(rest)
    if m:
        start, end = _hhmm(*(m.groups()[:5] + (False,))), _hhmm(*(m.groups()[5:] + (True,)))
        if start and end and start != end:
            return {"sleep": [start, end]}
        return {"sleep": None}
    return {"sleep": None} if re.search(r"\bhours?\b", rest) else None


def read(text, goals=()):
    t = clean(text)
    if not t:
        return None
    if _LEFT.fullmatch(t):
        return {"ask": "left"}
    if _MISSED.fullmatch(t):
        return {"in_app": True}
    m = _PRAYED.fullmatch(t)
    if m and _PRAYER_REST.fullmatch(m.group(1) or ""):
        if _PAST.search(t):
            return {"in_app": True}
        return {"prayers": [p for p in PRAYERS if re.search(r"\b(?:" + NAMES[p] + r")\b", m.group(1) or "")]}
    m = _SLEPT.fullmatch(t)
    if m:
        return _sleep(m.group(1))
    m = _DID.fullmatch(t)
    if m:
        got = _goal(m.group(1), m.group(2), goals)
        return {"in_app": True} if got and _PAST.search(t) else got
    return None
