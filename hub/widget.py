"""GET /widget: a tiny "how's everything" for an iPhone Home Screen widget or a Siri Shortcut (Dec 15 wave 2).

A web app can't put a widget on the Home Screen, so the free Scriptable app does it: phone_web/hikari-widget.js
(served at /hikari-widget.js) fetches this every ~15 min and draws it. Shortcuts can read the same JSON
("Get Contents of URL" -> "Get Dictionary Value" headline). Only cheap, cached reads; no network.
Python 3.8, stdlib only."""
import time
from datetime import datetime

import hub_timers


def _span(s):
    s = int(s or 0)
    h, m = s // 3600, s % 3600 // 60
    return "{}h {}m".format(h, m) if h else "{}m".format(m)


def _clock(dt):
    return dt.strftime("%I:%M %p").lstrip("0")


def next_event(events, now):
    """The next timed event today/tomorrow from the planner's cached list: (title, start) or None."""
    best = None
    for e in events or ():
        try:
            if e.get("all_day") or e["start"] <= now:
                continue
            if best is None or e["start"] < best["start"]:
                best = e
        except (KeyError, TypeError):
            continue
    return (best["title"], best["start"]) if best else None


def summary(live, events=None, waiting=0, now=None):
    """live = Hub.live(); events = cached calendar events; waiting = Actions count. A small dict."""
    now = now or datetime.now()
    live = live or {}
    out = {"at": int(time.time()), "pc": bool(live.get("pc_online")), "waiting": int(waiting or 0)}
    pres = live.get("presence") or {}
    if pres:
        out["you"] = {"desk": "at desk", "room": "in room", "away": "away"}.get(pres.get("zone"), "-")
        out["you_for"] = _span(pres.get("for_s"))
    elif (live.get("phone") or {}).get("state"):
        out["you"] = live["phone"]["state"]
    if live.get("temp_c") is not None:
        out["hub_temp"] = live["temp_c"]
    if live.get("power_mode"):
        out["power"] = live["power_mode"]
    if live.get("playing"):
        out["playing"] = str(live["playing"])[:60]
    if live.get("timers"):
        label, left = live["timers"][0]
        out["timer"] = "{} in {}".format(hub_timers.short(label), _span(left))
    nxt = next_event(events, now)
    if nxt:
        ahead = (nxt[1].date() - now.date()).days  # Dec 22: Thursday's event looked like today's
        day = "" if ahead <= 0 else "tomorrow " if ahead == 1 else nxt[1].strftime("%a ")
        out["next"] = "{} {}at {}".format(nxt[0][:40], day, _clock(nxt[1]))
    alerts = live.get("alerts") or []
    if alerts:
        out["alert"] = str(alerts[0])[:80]
    # one line for Siri / a small widget, most useful first
    if out.get("alert"):
        head = out["alert"]
    elif out.get("timer"):
        head = out["timer"]
    elif out.get("next"):
        head = "Next: " + out["next"]
    else:
        head = "All quiet"
    if out["waiting"]:
        head += " · {} waiting".format(out["waiting"])
    out["headline"] = head
    return out
