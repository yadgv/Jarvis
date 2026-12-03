"""Quick commands answered with no model, shared by PC Hikari and the room hub (B1 step 2, Dec 3).

The patterns and replies live in persona/commands.json (plain data), so a fix there reaches
both. answer(text, device) gives the reply or None. Python 3.8, stdlib only (runs on the Nano).
"""
import json
import os
import re
from datetime import datetime

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "persona", "commands.json")
_cache = {}


def commands():
    if "c" not in _cache:
        with open(PATH, encoding="utf-8") as f:
            data = json.load(f)
        _cache["c"] = [(name, re.compile(c["ask"]), re.compile(c["not"]) if c.get("not") else None, c["reply"],
                        tuple(c.get("on", ("pc", "hub"))))
                       for name, c in data.items() if not name.startswith("_")]
    return _cache["c"]


def ordinal(n):
    return "{}{}".format(n, "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th"))


def fill(reply, now):
    return reply.format(time="{}:{}".format(now.strftime("%I").lstrip("0") or "12", now.strftime("%M %p")),
                        weekday=now.strftime("%A"), day=ordinal(now.day), month=now.strftime("%B"))


def answer(text, device="pc", now=None):
    """(command name, reply) for a quick command on this device, or None. text: cleaned, lower case."""
    t = (text or "").strip().lower()
    for name, ask, not_, reply, on in commands():
        if device in on and ask.search(t) and not (not_ and not_.search(t)):
            return name, fill(reply, now or datetime.now())
    return None
