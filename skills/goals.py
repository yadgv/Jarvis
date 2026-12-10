"""Goals (like Muse's goals system): ongoing objectives Hikari keeps pushing on.

'My goal is to move into my own place by May' / 'help me get my AWS cert'.
A free model breaks the goal into 3-7 concrete steps; the goal goes into his
mind (so recall and the background thinker see it), and every few days
Hikari checks in with the next open step (phone first). He says 'done with
<step>' and the goal moves on. Steps that spend money or delete things are
his to do; Hikari only plans, researches and reminds.
Saved in memory/goals.json.
"""
import json
import os
import re
import threading
import time

import config

CHECK_IN_DAYS = 3
_lock = threading.Lock()
_started = False


def _path():
    return os.path.join(config.MEMORY_DIR, "goals.json")


def _load():
    try:
        with open(_path(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def _save(goals):
    with open(_path(), "w", encoding="utf-8") as f:
        json.dump(goals, f, indent=1)


def _plan(goal, by):
    from brain import llm
    try:
        text = llm.complete("Break Ziad's goal into 3-7 concrete, small next steps in order. Reply with a JSON list "
                            "of short strings only. No step may spend money or delete anything for him; phrase "
                            "those as 'decide/choose ...'.", goal + (f" (by {by})" if by else ""), 300,
                            free_only=True)
        steps = json.loads(re.search(r"\[.*\]", text, re.S).group(0))
        steps = [str(s).strip() for s in steps if str(s).strip()][:7]
        if steps:
            return steps
    except Exception as e:  # noqa: BLE001
        print(f"[goals] planning failed: {e}")
    return ["Write down what 'done' looks like", "Pick the first small step and do it"]


def _find(goals, words):
    words = (words or "").lower().strip()
    live = [g for g in goals if not g.get("done")]
    if not words:
        return live[-1] if live else None
    for g in live:
        if words in g["goal"].lower() or any(words in s["text"].lower() for s in g["steps"]):
            return g
    best = max(live, key=lambda g: len(set(words.split()) & set((g["goal"] + " " + " ".join(
        s["text"] for s in g["steps"])).lower().split())), default=None)
    return best


def _next(g):
    return next((s for s in g["steps"] if not s.get("done")), None)


def set_goal(a):
    goal = (a.get("goal") or "").strip()
    if not goal:
        return "What's the goal?"
    by = (a.get("by") or "").strip()
    steps = _plan(goal, by)
    g = {"goal": goal, "by": by, "steps": [{"text": s} for s in steps], "created": time.time(),
         "check": time.time() + CHECK_IN_DAYS * 86400}
    with _lock:
        goals = _load()
        goals.append(g)
        _save(goals)
    try:
        from skills import mind_tools
        if mind_tools.enabled():
            mind_tools.get().add("idea", "Goal: " + goal, "Steps:\n" + "\n".join("- " + s for s in steps),
                                 source="goal")
    except Exception as e:  # noqa: BLE001
        print(f"[goals] mind: {e}")
    return (f"Goal set: {goal}. Plan: " + "; ".join(f"{i + 1}. {s}" for i, s in enumerate(steps)) +
            f". I'll check in every {CHECK_IN_DAYS} days.")


def goal_step_done(a):
    with _lock:
        goals = _load()
        g = _find(goals, a.get("words"))
        if not g:
            return "No open goal like that."
        words = (a.get("words") or "").lower()
        step = next((s for s in g["steps"] if not s.get("done") and words and words in s["text"].lower()), None) \
            or _next(g)
        if step:
            step["done"] = time.time()
        nxt = _next(g)
        if not nxt:
            g["done"] = time.time()
        _save(goals)
    if not nxt:
        return f"That's the whole goal done: {g['goal']}. Well done, sir."
    return f"Ticked off '{step['text'] if step else ''}'. Next: {nxt['text']}."


def list_goals(a=None):
    goals = [g for g in _load() if not g.get("done")]
    if not goals:
        return "No open goals."
    out = []
    for g in goals:
        done = sum(1 for s in g["steps"] if s.get("done"))
        nxt = _next(g)
        out.append(f"- {g['goal']}" + (f" (by {g['by']})" if g.get("by") else "") +
                   f": {done}/{len(g['steps'])} steps done" + (f"; next: {nxt['text']}" if nxt else ""))
    return "\n".join(out)


def drop_goal(a):
    with _lock:
        goals = _load()
        g = _find(goals, a.get("words"))
        if not g:
            return "No open goal like that."
        goals.remove(g)
        _save(goals)
    return f"Dropped the goal: {g['goal']}."


def _tell(text):
    try:
        import telegram_bot
        if telegram_bot.notify(text):
            return
    except Exception as e:  # noqa: BLE001
        print(f"[goals] phone: {e}")
    from skills import timers
    timers.announce(text)


def check_in(now=None):
    """Nudge about goals whose check-in is due; returns the messages."""
    now = now or time.time()
    said = []
    with _lock:
        goals = _load()
        for g in goals:
            nxt = None if g.get("done") else _next(g)
            if nxt and now >= g.get("check", 0):
                said.append(f"Goal check-in, sir: {g['goal']}. Next step: {nxt['text']}. "
                            "Tell me when it's done, or if you want help with it.")
                g["check"] = now + CHECK_IN_DAYS * 86400
        if said:
            _save(goals)
    for text in said:
        _tell(text)
    return said


def _loop():
    while True:
        try:
            check_in()
        except Exception as e:  # noqa: BLE001
            print(f"[goals] {e}")
        time.sleep(3600)


def start():
    global _started
    if not _started:
        _started = True
        threading.Thread(target=_loop, daemon=True, name="goals").start()


SKILLS = [
    {"name": "set_goal", "description": (
        "Set an ongoing goal ('my goal is to...', 'help me get X done by May'): Hikari plans the steps, keeps it "
        "in mind and checks in every few days with the next step."),
     "parameters": {"type": "object", "properties": {
         "goal": {"type": "string"}, "by": {"type": "string", "description": "deadline in his words, if any"}},
         "required": ["goal"]},
     "run": set_goal},
    {"name": "goal_step_done", "description": "He finished a step of a goal ('done with the resume step').",
     "parameters": {"type": "object", "properties": {"words": {"type": "string"}}},
     "run": goal_step_done},
    {"name": "list_goals", "description": "His open goals and how far along each is.",
     "parameters": {"type": "object", "properties": {}}, "run": list_goals},
    {"name": "drop_goal", "description": "Drop/cancel one of his goals by its words.",
     "parameters": {"type": "object", "properties": {"words": {"type": "string"}}, "required": ["words"]},
     "run": drop_goal},
]
