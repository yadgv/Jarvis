"""Learns from being corrected: when he says "no, that's wrong", "I said Tuesday" or "stop doing that",
a free model turns the last exchange plus the correction into one short lesson ("When he says 'the
playlist' he means Apple Music, not YouTube"). Lessons are saved in memory/lessons.json and the ones that
match what he's talking about go into the system prompt, so the same mistake doesn't happen twice.

Free models only (never Claude), runs in the background, never raises. Off with LESSONS = False in config.py.
"""
import json
import os
import re
import threading
import time

import config

MAX_LESSONS = 60
IN_PROMPT = 4
MAX_CHARS = 220
FILE = "lessons.json"

# He's telling Hikari the last answer or action was wrong.
CORRECTION = re.compile(
    r"^\s*(?:no+|nope|nah|wrong|incorrect)\b[,.!]?|"
    r"\b(?:that'?s|that is|you'?re|you are|it'?s|you got (?:it|that))\s+(?:(?:so|totally|completely|all)\s+)?"
    r"(?:wrong|not right|not true|not correct|incorrect|false)\b|"
    r"\bthat'?s not what i (?:said|asked|meant|want(?:ed)?)\b|\bi (?:said|meant|asked for)\b|"
    r"\b(?:stop|quit|don'?t|do not|never)\s+(?:\w+\s+){0,2}?(?:doing|saying|adding|putting|calling|"
    r"opening|playing|asking)\b|\bwhy (?:did|would) you\b|\byou (?:forgot|missed|messed up|didn'?t)\b|"
    r"\bnot (?:that|this) one\b|\bi told you\b", re.I)

SYSTEM = (
    "Ziad just corrected his voice assistant, Hikari. From the exchange, write ONE short lesson Hikari "
    "should follow from now on so the mistake doesn't happen again, as a rule in the third person "
    "(e.g. \"When he says 'my playlist', use Apple Music, not YouTube.\" or \"He goes to Courtice "
    "Secondary, not Clarington.\"). Only what the correction shows; no guesses. If it isn't really a "
    "correction of Hikari (he's talking to someone else, or just chatting), answer exactly: none.")


def _path():
    return os.path.join(config.MEMORY_DIR, FILE)


def load() -> list:
    try:
        with open(_path(), encoding="utf-8") as f:
            data = json.load(f)
        return [x for x in data if isinstance(x, dict) and x.get("lesson")]
    except (OSError, ValueError):
        return []


def _save(items):
    os.makedirs(config.MEMORY_DIR, exist_ok=True)
    tmp = _path() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(items[-MAX_LESSONS:], f, indent=1, ensure_ascii=False)
    os.replace(tmp, _path())


def _words(text):
    return {w for w in re.findall(r"[a-z0-9']{3,}", (text or "").lower())
            if w not in ("the", "and", "his", "him", "not", "when", "says", "say", "with", "for", "from", "that")}


def is_correction(user_text: str) -> bool:
    return bool(CORRECTION.search(user_text or ""))


def clean(text: str) -> str:
    """Model output -> one lesson line, or "" if it said none / nothing usable."""
    t = (text or "").strip().strip("\"'` ").splitlines()
    t = t[0].strip().strip("\"'` ") if t else ""
    t = re.sub(r"^(?:lesson|rule)\s*:\s*", "", t, flags=re.I)
    t = t.strip("\"'` ")
    if not t or t.lower().rstrip(".") in ("none", "n/a", "nothing") or len(t.split()) < 4:
        return ""
    return t[:MAX_CHARS]


def add(lesson: str, now=None) -> bool:
    """Saves a lesson unless a near copy is already there (then it's refreshed to newest). True if new."""
    items = load()
    new = _words(lesson)
    for i, it in enumerate(items):
        old = _words(it["lesson"])
        if new and old and len(new & old) / len(new | old) >= 0.6:
            it.update(lesson=lesson, t=now or time.time(), seen=it.get("seen", 1) + 1)
            items.append(items.pop(i))
            _save(items)
            return False
    items.append({"lesson": lesson, "t": now or time.time(), "seen": 1})
    _save(items)
    return True


def relevant(about: str, limit: int = IN_PROMPT) -> list:
    """The lessons that share words with what he's talking about, best first, plus the newest one."""
    items = load()
    if not items:
        return []
    q = _words(about)
    scored = sorted(((len(_words(it["lesson"]) & q), it.get("seen", 1), i) for i, it in enumerate(items)), reverse=True)
    pick = [i for score, _, i in scored if score > 0][:limit]
    newest = len(items) - 1
    if newest not in pick and time.time() - items[newest].get("t", 0) < 3 * 86400 and len(pick) < limit + 1:
        pick.append(newest)
    return [items[i]["lesson"] for i in pick]


def prompt_lines(about: str) -> str:
    if not getattr(config, "LESSONS", True):
        return ""
    got = relevant(about)
    if not got:
        return ""
    return "\nLessons from his past corrections (follow them):\n" + "\n".join(f"- {x}" for x in got)


def learn(user_text: str, last_exchange: list):
    """Called after each turn with the exchange before it. Starts a background lesson if he corrected Hikari."""
    if not getattr(config, "LESSONS", True) or not is_correction(user_text) or len(last_exchange) < 2:
        return
    if user_text.lstrip().startswith("["):
        return
    asked = last_exchange[-2].get("content", "")
    said = re.sub(r"\s*\[tools used:.*\]$", "", last_exchange[-1].get("content", ""))

    def work():
        try:
            from brain import llm
            text = llm.complete(SYSTEM, f"Ziad: {asked}\nHikari: {said}\nZiad (correcting): {user_text}",
                                max_tokens=80, small=True, free_only=True)
            lesson = clean(text)
            if lesson:
                print(f"[lessons] {'learned' if add(lesson) else 'refreshed'}: {lesson}")
        except Exception as e:
            print(f"[lessons] skipped ({type(e).__name__})")
    threading.Thread(target=work, daemon=True, name="lessons").start()
