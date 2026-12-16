"""Where desk apps get live data and do things on the PC.

Each hook is a plain function that can be swapped (tests, the hub, the core):
    hooks.set("weather", fn)
Defaults reach into Hikari lazily and never raise: a missing feature shows
as "--" on the desk instead of breaking the frame.
"""
import threading
import time

_cache = {}


_busy = set()


def _cached(key, secs, fn):
    """Last value at once; refresh in the background when older than secs, so
    a slow network never stalls a projector frame. None until the first fetch."""
    hit = _cache.get(key)
    if (hit is None or time.time() - hit[0] >= secs) and key not in _busy:
        _busy.add(key)

        def fetch():
            try:
                val = fn()
            except Exception as e:  # never break a frame
                print("[desk apps] %s: %s" % (key, e))
                val = hit[1] if hit else None
            _cache[key] = (time.time(), val)
            _busy.discard(key)
        threading.Thread(target=fetch, daemon=True, name="desk-" + key).start()
    return hit[1] if hit else None


def _weather():
    from skills import weather
    return weather.get_weather({})


def _now_playing():
    from audio import tts
    np = getattr(tts, "_now_playing", None)
    if isinstance(np, dict):
        return {"title": np.get("title") or np.get("name") or "", "artist": np.get("artist") or "", "playing": True}
    if isinstance(np, str) and np:
        return {"title": np, "artist": "", "playing": True}
    return None


def _media(action):
    from skills import pc_control
    return pc_control.media({"action": action})


def _events():
    """[(when 'HH:MM' or 'all day', title)] for the next 24 h."""
    from datetime import datetime, timedelta
    from skills import calendar_events
    now = datetime.now()
    out = []
    for begin, all_day, _end, title, _where in sorted(calendar_events.events_between(now, now + timedelta(days=1)),
                                                      key=lambda e: str(e[0])):
        out.append(("all day" if all_day else begin.strftime("%H:%M"), title))
    return out[:5]


def _announce(text):
    from skills import timers
    timers.announce(text)


def _open_url(url):
    import webbrowser
    webbrowser.open(url)


_hooks = {
    "weather": lambda: _cached("weather", 900, _weather),
    "now_playing": lambda: _cached("now_playing", 3, _now_playing),
    "events": lambda: _cached("events", 300, _events),
    "media": _media,
    "announce": _announce,
    "open_url": _open_url,
}


def set(name, fn):  # noqa: A001 - short name on purpose
    _hooks[name] = fn


def call(name, *args):
    fn = _hooks.get(name)
    if fn is None:
        return None
    try:
        return fn(*args)
    except Exception as e:
        print("[desk apps] hook %s: %s" % (name, e))
        return None
