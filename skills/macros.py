"""Voice macros: "when I say 'study time', open Canvas, Apple Music and Notes".

Hikari saves the steps in memory/macros.json and, when he hears the phrase
again, runs each step through the simple-command parser in brain/offline.py,
so no model (and no internet) is needed to save or run one."""
import json
import os
import re

import config

MAX_DEPTH = 3   # a macro can run another macro, but not loop forever

_VERBS = ("open", "launch", "start", "run", "play", "pause", "resume", "stop", "skip", "next", "set",
          "turn", "lock", "mute", "unmute", "close", "clear", "remind", "volume", "lights", "light")
_Q = "[\"'‘’“”]"
_VERB_AHEAD = r"(?=(?:" + "|".join(_VERBS) + r")\b)"
# The phrase: in quotes, or else up to a comma or the first command word.
_PH = rf"(?:{_Q}(?P<q>[^\"'\u2018\u2019\u201c\u201d]+){_Q},?\s*|(?P<p>[^,\"']+?)(?:,\s*|\s+{_VERB_AHEAD}))"
_DEFINE = [
    re.compile(rf"^(?:from now on,? )?(?:when(?:ever)?|if) i say {_PH}"
               r"(?:you should |i want you to |please |can you |just )?(?:to )?(?P<s>.+)$"),
    re.compile(r"^(?:make|create|add|save|set up|new)(?: me)? (?:a |an )?(?:new )?(?:voice )?(?:macro|shortcut|routine)"
               rf"(?: called| named| for)? (?:{_Q}(?P<q>[^\"']+){_Q}|(?P<p>[^,:\"']+?))"
               r"(?:,| that| which| to|:)\s+(?:will |should |does )?(?P<s>.+)$"),
]
_DELETE = re.compile(rf"^(?:delete|remove|forget|get rid of)(?: the| my)? (?:macro|shortcut|routine)"
                     rf"(?: called| named)? {_Q}?(.+?){_Q}?$|^(?:delete|remove|forget)(?: the| my)? {_Q}?(.+?){_Q}? "
                     r"(?:macro|shortcut|routine)$")
_LIST = re.compile(r"\b(?:what|which|list|show)\b.*\b(?:macros|shortcuts|routines)\b")
_RUN_PREFIX = re.compile(r"^(?:run|do|start|begin|it's|its|it is|time for)(?: the| my)? ")


def _path():
    return os.path.join(config.MEMORY_DIR, "macros.json")


def _load() -> dict:
    try:
        with open(_path(), encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(data: dict):
    os.makedirs(config.MEMORY_DIR, exist_ok=True)
    with open(_path(), "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def _key(phrase: str) -> str:
    t = re.sub(r"[^a-z0-9' ]+", " ", (phrase or "").lower())
    t = re.sub(r"^(?:hey |ok |okay )?jarvis\b", "", t)
    t = re.sub(r"\s+", " ", t).strip(" '")
    return re.sub(r"\s+(?:macro|shortcut|routine)$", "", t)


def split_steps(text: str) -> list:
    """'open Canvas, Apple Music and Notes then lock the screen' ->
    ['open canvas', 'open apple music', 'open notes', 'lock the screen']."""
    parts = re.split(r"\s*(?:,\s*(?:and\s+)?(?:then\s+)?|;\s*|\s+and then\s+|\s+then\s+|\s+and\s+|\s+also\s+)\s*",
                     text.strip().rstrip(".!"))
    steps, verb = [], ""
    for p in parts:
        p = p.strip().strip("\"'").strip()
        if not p:
            continue
        first = p.split()[0]
        if first in _VERBS:
            verb = first
        elif verb:
            p = f"{verb} {p}"
        steps.append(p)
    return steps


def save_macro(a) -> str:
    phrase = _key(a.get("phrase", ""))
    steps = a.get("steps") or []
    if isinstance(steps, str):
        steps = split_steps(steps.lower())
    steps = [s.strip().lower() for s in steps if str(s).strip()]
    if not phrase or not steps:
        return "Couldn't save that macro: it needs a phrase and at least one step."
    data = _load()
    data[phrase] = {"steps": steps}
    _save(data)
    return f"Done, sir. When you say {phrase}, I'll {_said(steps)}."


def _said(steps) -> str:
    return steps[0] if len(steps) == 1 else ", ".join(steps[:-1]) + " and " + steps[-1]


def delete_macro(a) -> str:
    phrase = _key(a.get("phrase", ""))
    data = _load()
    if phrase not in data:
        return f"Couldn't find a macro called {phrase}."
    del data[phrase]
    _save(data)
    return f"Deleted the {phrase} macro, sir."


def list_macros(a=None) -> str:
    data = _load()
    if not data:
        return "No macros yet, sir. Say something like: when I say study time, open Canvas and Notes."
    return "Your macros: " + "; ".join(f"{k}: {_said(v.get('steps', []))}" for k, v in data.items()) + "."


def find(text: str):
    """The macro name if the request is just its phrase ("study time", "run study time"), else None."""
    data = _load()
    if not data:
        return None
    t = _key(text)
    for cand in (t, _RUN_PREFIX.sub("", t)):
        if cand in data:
            return cand
    return None


def _do_step(step: str, depth: int) -> str:
    from brain import offline
    import skills
    name = find(step)
    if name:
        return _run(name, depth + 1)
    found = offline._command(offline._clean(step), macros=False)
    if not found:
        return f"couldn't {step}"
    tool, args = found
    if tool == "say":
        return ""
    out = str(skills.run(tool, args))
    if tool == "open_app" and re.match(r"i don't know an app", out, re.I):
        app = args.get("name", "")
        url = getattr(config, "CANVAS_URL", "") if app == "canvas" else ""
        if url:
            from skills import quick_actions
            return "" if not re.match(r"couldn't", quick_actions.open_url(url), re.I) else f"couldn't {step}"
        return f"couldn't {step}"
    return f"couldn't {step}" if re.match(r"(?:couldn't|could not|unknown tool|no )", out, re.I) else ""


def _run(name: str, depth: int = 0) -> str:
    if depth >= MAX_DEPTH:
        return f"couldn't run {name} (macros call each other in a loop)"
    steps = _load().get(name, {}).get("steps", [])
    fails = [f for f in (_do_step(s, depth) for s in steps) if f]
    return "; ".join(fails)


def run_macro(a) -> str:
    name = find(a.get("phrase", "")) or _key(a.get("phrase", ""))
    if name not in _load():
        return f"Couldn't find a macro called {name}."
    print(f"[macros] running '{name}'")
    fails = _run(name)
    if fails:
        return f"Ran {name}, sir, but I {fails.replace('; ', ', and ')}."
    return f"{name[0].upper() + name[1:]}, sir. All set."


def parse(t: str):
    """For brain/offline.py: (tool, args) when the cleaned request defines, deletes, lists or runs a
    macro, else None."""
    if not t:
        return None
    for pat in _DEFINE:
        m = pat.match(t)
        if m:
            steps = split_steps(re.sub(r"^(opens|launches|starts|plays)\b", lambda v: v.group(1)[:-1], m.group("s")))
            if steps:
                return "save_macro", {"phrase": m.group("q") or m.group("p"), "steps": steps}
    m = _DELETE.match(t)
    if m:
        return "delete_macro", {"phrase": m.group(1) or m.group(2)}
    if _LIST.search(t) and re.search(r"\bmy\b|\bdo i have\b|\bare there\b|\blist\b", t):
        return "list_macros", {}
    name = find(t)
    if name:
        return "run_macro", {"phrase": name}
    return None


_PHRASE = {"type": "string", "description": "The trigger phrase, e.g. 'study time'"}
SKILLS = [
    {
        "name": "save_macro",
        "description": ("Save a voice macro: when the user says the phrase, run the steps. Use when he says "
                        "'when I say X, do Y' or 'make a shortcut called X'. Each step is a short simple command "
                        "like 'open canvas', 'open apple music', 'volume 30', 'lock the screen'."),
        "parameters": {"type": "object", "properties": {
            "phrase": _PHRASE,
            "steps": {"type": "array", "items": {"type": "string"}}},
            "required": ["phrase", "steps"]},
        "run": save_macro,
    },
    {
        "name": "run_macro",
        "description": "Run a saved voice macro by its phrase.",
        "parameters": {"type": "object", "properties": {"phrase": _PHRASE}, "required": ["phrase"]},
        "run": run_macro,
    },
    {
        "name": "list_macros",
        "description": "List the saved voice macros and their steps.",
        "parameters": {"type": "object", "properties": {}},
        "run": list_macros,
    },
    {
        "name": "delete_macro",
        "description": "Delete a saved voice macro by its phrase.",
        "parameters": {"type": "object", "properties": {"phrase": _PHRASE}, "required": ["phrase"]},
        "run": delete_macro,
    },
]
