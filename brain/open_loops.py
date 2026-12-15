"""Open loops: when he mentions something he has to do at a time ("I need to email my teacher tomorrow",
"I gotta finish the lab by Friday") and no reminder was set that turn, Hikari sets one himself, without
asking (ziad, Dec 15: "he shouldn't need my permission for more stuff"), and tells him on Telegram.

A free model reads the time ("tomorrow" alone = 9 AM, "tonight" = 7 PM, "by Friday" = the day before at
6 PM, "later" = in 2 hours). Background thread, free models only, never raises. Off: OPEN_LOOPS = False.
"""
import json
import re
import threading
import time
from datetime import datetime

import config

FILE = "open_loops.json"
SAME_FOR = 12 * 3600  # the same thing said twice in 12 h is one reminder

_DUTY = re.compile(r"\bi\s*(?:need to|have to|has to|got to|gotta|must|should|'?ll|will|am going to|'m going to|"
                   r"'?m gonna|am gonna|wanna|want to|promised to|forgot to)\s+(?!be\b|think\b|see\b|go to sleep\b)\w+",
                   re.I)
_WHEN = re.compile(r"\b(?:today|tonight|tomorrow|this (?:morning|afternoon|evening|weekend)|later|"
                   r"(?:on |by |next )?(?:mon|tues|wednes|thurs|fri|satur|sun)day|next week|by (?:noon|tonight|tomorrow)|"
                   r"(?:at|by|before) \d{1,2}(?::\d\d)?\s*(?:am|pm|a\.m\.|p\.m\.)?|in (?:an?|\d+) (?:min|minute|hour)s?)\b",
                   re.I)
_DONE_TOOLS = ("set_reminder", "set_timer", "add_calendar_event", "move_calendar_event", "add_task")

SYSTEM = (
    "Ziad told his assistant something he has to do. Reply with ONLY JSON: "
    "{\"task\": \"<short task in his words, second person, e.g. 'email Mr. Lee about the lab'>\", "
    "\"when\": \"YYYY-MM-DDTHH:MM\"} for when to remind him, local time. Rules: a stated time wins; "
    "'tomorrow' or a weekday with no time = 9:00 that day; 'tonight' = 19:00; 'this afternoon' = 14:00; "
    "'by <day>' = the day before at 18:00; 'later' = 2 hours from now; 'in N minutes/hours' = now plus that. "
    "If it isn't a real to-do of his (a question, a joke, something already done, someone else's task), "
    "reply {\"task\": \"\"}.")


def worth_checking(user_text, tools_used) -> bool:
    if not getattr(config, "OPEN_LOOPS", True):
        return False
    t = user_text or ""
    if t.lstrip().startswith("[") or t.rstrip().endswith("?") or re.search(r"\bremind me\b", t, re.I):
        return False  # system notes, questions, and "remind me" (the reminder tool handles that)
    if any(str(x).startswith(_DONE_TOOLS) for x in tools_used or ()):
        return False
    return bool(_DUTY.search(t) and _WHEN.search(t))


def parse(text):
    """Model JSON -> (task, datetime) or None. Forgiving; past times are dropped."""
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        return None
    try:
        data = json.loads(m.group(0))
        task = str(data.get("task") or "").strip().rstrip(".")
        if not task:
            return None
        due = datetime.fromisoformat(str(data.get("when") or "").strip()[:16])
    except (ValueError, TypeError, AttributeError):
        return None
    if due.tzinfo:
        due = due.astimezone().replace(tzinfo=None)
    if due <= datetime.now():
        return None
    return task[:150], due


def _seen(task, now):
    """True if a near copy of this task got a reminder in the last 12 h; records it if not."""
    from brain import memory
    items = [x for x in memory._read(FILE, []) if now - x.get("t", 0) < SAME_FOR]
    words = set(re.findall(r"[a-z0-9]{3,}", task.lower()))
    for x in items:
        old = set(re.findall(r"[a-z0-9]{3,}", x.get("task", "").lower()))
        if words and old and len(words & old) / len(words | old) >= 0.5:
            return True
    items.append({"task": task, "t": now})
    memory._write(FILE, items[-50:])
    return False


def handle(user_text):
    """The background part: ask a free model when, set the reminder, tell him. Returns the reminder line or ""."""
    from brain import llm
    from skills import reminders
    now = datetime.now()
    stamp = now.strftime("%A %Y-%m-%d %H:%M")
    got = parse(llm.complete(SYSTEM, f"Now: {stamp}\nHe said: {user_text}", max_tokens=80, small=True,
                             free_only=True))
    if not got:
        return ""
    task, due = got
    if _seen(task, time.time()):
        return ""
    line = reminders.set_reminder({"text": task, "when": due.isoformat(timespec="minutes")})
    if not line.startswith("Reminder set"):
        return ""
    print(f"[open loops] {line}")
    try:
        import telegram_bot
        telegram_bot.notify(f"{line} (you said: \"{user_text[:120]}\"). Say \"cancel that reminder\" if not.")
    except Exception as e:
        print(f"[open loops] no Telegram note ({type(e).__name__})")
    return line


def run_in_background(user_text, tools_used):
    if not worth_checking(user_text, tools_used):
        return

    def work():
        try:
            handle(user_text)
        except Exception as e:
            print(f"[open loops] skipped ({type(e).__name__})")
    threading.Thread(target=work, daemon=True, name="open-loops").start()
