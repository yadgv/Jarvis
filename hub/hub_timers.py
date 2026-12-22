"""Timers, alarms and reminders on the hub: "what timers do I have", "how long is left on the pasta timer",
"cancel the 20 minute timer", "cancel my alarm", "add 5 minutes to my timer".

Dec 22: only setting them worked. Asking or cancelling one went to the chat brain, which has no controls and
made something up, "cancel the pasta timer" cancelled everything (his alarm too), and a hub restart lost them
all. No model, no network. Python 3.8, stdlib only. An entry is (when: datetime, label: what he said).
"""
import re
from datetime import datetime, timedelta

import later

LISTS = re.compile(r"\b(?:what|which|any|list|show|how many|do i have|are there|when|is there|tell me)\b")
SETS = re.compile(r"^(?:please )?(?:set|start|make|create|put|remind me|wake me|add an?|new)\b")
LEFT = re.compile(r"\bhow (?:much time|long|much longer|many minutes)\b|\btime left\b")
THINGS = re.compile(r"\b(timer|alarm|reminder)(s?)\b")
CANCEL = re.compile(r"^(?:please |can you |could you )?(?:cancel|stop|clear|delete|remove|turn off|end|forget|kill)\b")
EXTEND = re.compile(r"^(?:please |can you |could you )?(?:add|extend|give (?:me|it))\b")
SNOOZE = re.compile(r"^(?:please )?(?:snooze|(?:give me )?\S+ more minutes?)\b")
AWAKE = re.compile(r"^(?:okay |ok )?(?:stop(?: it)?|i'?m (?:up|awake)|enough|turn (?:it|that|the alarm) off|"
                   r"(?:stop|turn off) (?:the|my) alarm|be quiet|shut up)$")
_FILL = set("a an the my that this last of for on to at in all every please can could you me it one ones "
            "timer timers alarm alarms reminder reminders cancel stop clear delete remove turn off end forget kill "
            "set start is are there how much long longer many time left what which when does do have any go goes "
            "going done ring add more extend by give show list tell about i s running active currently".split())
KINDS = {"timer": ("timer", "light"), "alarm": ("alarm",), "reminder": ("reminder",)}


def kind(label):
    label = label or ""
    if label.startswith("remind me"):
        return "reminder"
    if later.is_alarm(label):
        return "alarm"
    return "light" if label.startswith("lights ") else "timer"


def name(label):
    """'pasta' for "set a pasta timer for 9 minutes" / "set a timer for 9 minutes for the pasta", else ""."""
    t = label or ""
    m = re.search(r"\btimer (?:called|named) (\w+(?: \w+)?)", t) or re.search(
        r"\b(?:minutes?|seconds?|hours?) (?:timer )?(?:for|to) (?:the |my )?(\w+(?: \w+)?)$", t) or re.search(
        r"^(?:please )?(?:set|start|make|create|put on)? ?(?:an? |the |my )?([a-z]+(?: [a-z]+)?) timer\b", t)
    got = m.group(1) if m else ""
    if re.search(r"\b(?:\d+|set|start|make|a|an|another|new|minutes?|hours?|seconds?|half|one|two|three|four|five|six|"
                 r"seven|eight|nine|ten|fifteen|twenty|thirty|forty|fifty|sixty|ninety)\b", got):
        return ""
    return got


def short(label):
    """A few words for the widget: 'pasta timer', 'call mom', 'alarm', 'timer'."""
    k = kind(label)
    if k == "reminder":
        return later.remind_what(label) or "reminder"
    if k == "timer":
        return (name(label) + " timer").strip()
    return label if k == "light" else k


def left(secs):
    secs = max(0, int(secs))
    if secs >= 86400:
        n = secs // 86400
        return "{} day{}".format(n, "s" * (n != 1))
    h, m, s = secs // 3600, secs % 3600 // 60, secs % 60
    if h:
        return "{} hour{}".format(h, "s" * (h != 1)) + (" and {} minute{}".format(m, "s" * (m != 1)) if m else "")
    if m >= 5 or (m and not s):
        m += s >= 30
        return "{} minute{}".format(m, "s" * (m != 1))
    if m:
        return "{} minute{} and {} second{}".format(m, "s" * (m != 1), s, "s" * (s != 1))
    return "{} second{}".format(s, "s" * (s != 1))


def describe(entry, now):
    when, label = entry
    k = kind(label)
    if k == "alarm":
        return "an alarm {}{}{}".format("at " if when.date() == now.date() else "", later.say_at(when, now),
                                       later.say_repeat(later.repeat(label)))
    if k == "reminder":
        at = later.say_at(when, now)
        return "a reminder {}{}{} to {}".format("at " if when.date() == now.date() else "", at,
                                               later.say_repeat(later.repeat(label)),
                                               later.remind_what(label) or "check something")
    if k == "light":
        return "{} at {}".format(label, later.say_at(when, now))
    return "{} timer with {} left".format(("the " + name(label)) if name(label) else "a", left((when - now).total_seconds()))


def _join(parts):
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]


def _named(t, items):
    """(the ones whose words he said, the words). "the pasta timer" -> pasta; "20 minute timer" -> 20 minute."""
    words = [w for w in re.findall(r"[a-z0-9:']+", t) if w not in _FILL]
    words = [w[:-1] if w in ("minutes", "hours", "seconds") else w for w in words]
    if not words:
        return items, []

    def has(label):
        got = {w[:-1] if w in ("minutes", "hours", "seconds") else w for w in re.findall(r"[a-z0-9:']+", label)}
        return all(w in got for w in words)
    return [e for e in items if has(e[1])], words


def answer(t, items, now=None, duration=None, move=None, drop=None, rang=None, again=None):
    """The reply, or None (not about running timers). items: the entries; drop(entry) cancels one;
    move(entry, when) changes its time; rang: (when, label) of the last alarm/timer that went off;
    again(label, when) sets it to ring again (snooze)."""
    now = now or datetime.now()
    order = list(items)  # as he set them: "cancel that reminder" = the newest
    items = sorted(items, key=lambda e: e[0])
    if SNOOZE.match(t) and rang and (now - rang[0]).total_seconds() < 900 and again:
        secs = (duration(t.replace(" more ", " ")) if duration else None) or 540
        again(rang[1], now + timedelta(seconds=secs))
        return "Okay sir, {} more.".format(left(secs))
    if rang and kind(rang[1]) == "alarm" and (now - rang[0]).total_seconds() < 300 and AWAKE.match(t):
        return "Okay sir, alarm off."
    m = THINGS.search(t)
    if not m or SETS.match(t):
        return None
    what, many = m.group(1), bool(m.group(2))
    mine = [e for e in items if kind(e[1]) in KINDS[what]]
    if EXTEND.match(t):
        secs = duration(re.sub(r"\b(?:more|extra|another)\b ?", "", t)) if duration else None
        if not secs or not move:
            return None
        rest = re.sub(r"\b(?:\d+|a|an|" + "|".join(["one", "two", "three", "four", "five", "ten", "fifteen", "twenty",
                                                   "thirty", "half", "another", "extra", "couple"])
                      + r") (?:(?:more|extra) )?(?:minutes?|seconds?|hours?)\b", " ", t)
        hits, _ = _named(rest, mine)
        if not hits:
            return "There's no {} running, sir.".format(what)
        entry = hits[0]
        at = entry[0] + timedelta(seconds=secs)
        move(entry, at)
        return "Added {}, sir. It ends at {}.".format(left(secs), later.say_at(at, now))
    if CANCEL.match(t):
        every = many or re.search(r"\b(?:all|every)\b", t)
        hits, words = _named(t, mine)
        if not mine:
            return "There's no {} {}, sir.".format(what, "running" if what == "timer" else "set")
        if not hits:
            return "I don't have a {} {}, sir. You have {}.".format(
                " ".join(words), what, _join([describe(e, now) for e in mine]))
        if len(hits) > 1 and not every and re.search(r"\b(?:that|last)\b", t):
            hits = [max(hits, key=order.index)]
        if len(hits) > 1 and not every:
            return "Which one, sir? You have {}.".format(_join([describe(e, now) for e in hits]))
        for e in hits:
            drop(e)
        if len(hits) == 1:
            nm = name(hits[0][1]) if what == "timer" else ""
            return "{} cancelled, sir.".format((nm + " " + what).strip().capitalize())
        return "All {} {}s cancelled, sir.".format(len(hits), what)
    if LISTS.search(t) or LEFT.search(t):
        hits, words = _named(t, mine)
        if words and not hits and not LEFT.search(t):
            return None  # "what alarm clock should I buy": not about his timers
        if not mine:
            return "You have no {}s {}, sir.".format(what, "running" if what == "timer" else "set")
        said = _join([describe(e, now) for e in (hits or mine)[:6]])
        return "You have {}, sir.".format(said)
    return None
