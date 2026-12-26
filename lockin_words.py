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
_DONE = r"(?:i'm|im|i am)(?: just| already| now| all)* done with"
_LEFT = re.compile(r"(?:what's|whats|what is) (?:still )?left(?: for me)?(?: to do)?(?: for)? today|"
                   r"what(?: else)? do i (?:still )?have left(?: to do)?(?: for)?(?: today)?|"
                   r"what(?: else do i| do i still) have to do today|what have i got left(?: to do)?(?: for)? today|"
                   r"(?:is there |have i got |do i have )?anything (?:still )?left(?: for me)?(?: to do)?(?: for)? today|"
                   r"(?:which|what) prayers (?:do i (?:still )?have|are(?: still)?) left(?: today)?|"
                   r"(?:have i|did i)(?: already)? (?:prayed|pray) (?:" + _ANY + r")(?: yet| today| already)?|"
                   r"(?:how's|hows|how is) my day going(?: so far)?")
_PRAYED = re.compile(r"(?:" + _I + r"(?:prayed|(?:did|finished|made|offered)(?= .*\b(?:" + _ANY + r")\b))|" + _DONE +
                     r"(?= .*\b(?:" + _ANY + r")\b))(?: (.+))?")
_PRAYER_REST = re.compile(r"(?:my |the |today's )*(?:(?:" + _ANY + r")(?: and |, | )?)*(?:prayers?|salah|salat)?"
                          r"(?: (?:at|in|with|on|early|late|together|now|today|yesterday|last night|this morning).*)?")
_MISSED = re.compile(r"i (?:have |just )?(?:missed|skipped|didn't pray|did not pray|haven't prayed|forgot(?: to pray)?|"
                     r"slept through)(?: praying| my| the| today's)* (?:" + _ANY + r")(?:(?: and |, | )(?:" + _ANY + r"))*"
                     r"(?: prayers?)?(?: (?:yet|again|at|in|on|by|because|today|yesterday|last night|this morning)\b.*)?")
_DID = re.compile(r"(?:" + _I + r"(?:did|done|finished|completed|(read))|" + _DONE + r"|(?:just )?finished) (.+)")
_SLEPT = re.compile(r"i (?:slept|was asleep)\b(.*)")
_TIME = r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)?|(midnight)|(noon)"
_FROM_TO = re.compile(r"(?:from |at )?(?:" + _TIME + r")\s*(?:to|until|till|and woke up at|-)\s*(?:" + _TIME + r")\b")
_PAST = re.compile(r"\b(?:yesterday|last night|the other day|(?:on|last) (?:mon|tues|wednes|thurs|fri|satur|sun)day)\b")
_COUNT = r"(?:\d+(?:[ :]\d+)?|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
_HOURS = re.compile(r"(?: for)?(?: about| around| only| like| almost| over)* " + _COUNT + r"(?: and a half)? hours?"
                    r"(?: and " + _COUNT + r" minutes?)?(?: of sleep)?(?: last night| today| tonight)?")
_AMOUNT = re.compile(r"\d|\b(?:pages?|minutes?|mins?|hours?)\b")
# Alone, these words are ordinary talk ("I did my bed", "I finished work"), not one of his goals.
_COMMON = set("no not read work study phone bed book open finish go do make start time day thing room desk call run on off "
              "at up out".split())
_SMALL = set("a an the my some of for in to and or with it min mins minute minutes hour hours page pages block blocks "
             "one two three four five six seven eight nine ten fifteen twenty thirty today now again".split())


def clean(text):
    t = (text or "").lower().replace("’", "'").replace("a.m.", "am").replace("p.m.", "pm")
    t = re.sub(r"[^a-z0-9':,\s-]", " ", t)
    t = re.sub(r"(?<![a-z])'|'(?![a-z])", " ", t)
    t = re.sub(r"\s+", " ", re.sub(r"\s*,\s*", ", ", t)).strip(" ,-")
    t = re.sub(r"^(?:(?:hey|ok|okay|hi)[ ,]+)?(?:hikari|nour|jarvis)\b[ ,]*", "", t)
    t = re.sub(r"[ ,]+(?:hikari|nour|jarvis|sir|please)$", "", t)
    t = re.sub(r"^(?:(?:okay|ok|and|so|now|well|alright|hey)\b[ ,]*)+", "", t)
    return t.strip(" ,")


def _key(text):
    """The words that tell goals apart: no numbers, no small words, no plural s."""
    out = []
    for w in re.findall(r"[a-z]+", text.lower().replace("'", "")):
        if w not in _SMALL and len(w) > 1:
            out.append(w[:-1] if len(w) > 3 and w.endswith("s") else w)
    return out


def _fits(said, name, part=True):
    """Do these key words mean this goal? All of its words (one more is fine if it has several), or, with part,
    some of them if that says enough: "my workout" for "Evening workout", but not "my bed" for "No phone in bed"."""
    if not said or not name:
        return False
    a, b = "".join(said).rstrip("s"), "".join(name).rstrip("s")  # "pushups" and "push-ups"
    if set(said) == set(name) or (len(a) > 3 and a == b):
        return True
    if set(name) < set(said):
        return len(set(name)) > 1 and len(set(said) - set(name)) == 1
    return part and set(said) < set(name) and not set(said) <= _COMMON


def _goal(verb, rest, goals):
    tiny = re.search(r"\b(?:tiny|small|short) (?:version|one)(?: (?:of|for))?\b", rest)
    if tiny:
        rest = rest.replace(tiny.group(0), " ")
    rest = re.sub(r"\b(?:this morning|this evening|tonight|already|just)\b", " ", _PAST.sub(" ", rest))
    said, exact = _key(rest), " ".join(clean(rest).split())
    sure = bool(_AMOUNT.search(rest))  # "10 pages": then even a common word is enough

    def named(words, name):
        key = _key(name)
        return _fits(words, key) and (sure or not set(key) <= _COMMON or len(set(key)) > 1)
    full = [g["id"] for g in goals if named(said, g.get("name") or "")]
    if verb and not full:  # a goal called "Read 10 pages"
        full = [g["id"] for g in goals if verb in _key(g.get("name") or "") and named([verb] + said, g["name"])]
    small = []
    for g in goals:
        key = _key(g.get("tiny") or "")
        if g["id"] not in full and key and (exact == clean(g["tiny"]) or len(set(key)) > 1 and _fits(said, key, False)):
            small.append(g["id"])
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
    if m and not re.sub(r"\b(?:last night|today|tonight|yesterday|from|for|about|around)\b", "",
                        rest[:m.start()] + rest[m.end():]).strip(" ,"):
        start, end = _hhmm(*(m.groups()[:5] + (False,))), _hhmm(*(m.groups()[5:] + (True,)))
        if start and end and start != end:
            return {"sleep": [start, end]}
        return {"sleep": None}
    return {"sleep": None} if _HOURS.fullmatch(rest) else None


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
