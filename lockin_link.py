"""PC Hikari's side of the Lock-in app (hub/lockin.py has the hub's, lockin_words.py the phrases).

When he asks "what's left today?" at the PC, the question goes straight to the room hub. No model, history,
usage log or memory sees it, and nothing falls through to them when the hub is off. The goal names and prayer
times are kept in memory/lockin.json; no file = the app isn't connected, and nothing here does anything."""
import json
import urllib.request

import lockin_words
from brain import memory

FILE = "lockin.json"
HIDDEN = "(Lock-in)"
UNREACHABLE = "I can't reach the hub, sir. Tap it in the app."


def _post(body, timeout=4):
    """POST /lockin/pc on the room hub: its JSON, or None."""
    import room_hub
    saved, hub = room_hub._load(), room_hub.hub_address()
    if not (hub and saved.get("token")):
        return None
    req = urllib.request.Request(f"http://{hub}:{room_hub.HUB_PHONE_PORT}/lockin/pc", data=json.dumps(body).encode(),
                                 headers={"X-Hub-Token": saved["token"], "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            out = json.loads(r.read(100_000) or b"{}")
            return out if isinstance(out, dict) and "error" not in out else None
    except (OSError, ValueError):
        return None


def refresh():
    """Fetch the goal names and prayer times (room_hub's heartbeat calls this now and then)."""
    got = _post({})
    if got and got.get("goals") is not None:
        got = got if got.get("times") else {}  # {} = he disconnected the app: forget it here too
        if got != _saved():
            memory._write(FILE, got)


def _saved():
    return memory._read(FILE, {})


def goal_names():
    return [g["name"] for g in _saved().get("goals", [])]


def times():
    return _saved().get("times", {})


def matches(text):
    saved = _saved()
    return bool(saved) and lockin_words.read(text, saved.get("goals", [])) is not None


def answer(text):
    """What to say, or None when it isn't for the Lock-in app."""
    if not matches(text):
        return None
    got = _post({"text": text})
    if got is None:
        return UNREACHABLE
    if not got.get("reply"):  # the hub's copy changed or is gone: look again
        refresh()
        return "I don't have that one, sir. Tap it in the app." if matches(text) else None
    return got["reply"]
