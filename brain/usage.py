"""Counts the tokens Hikari sends to the AI models, so savings can be measured.

Free models are counted by size (about 4 characters a token: close enough to
compare one day with another); Claude by the real numbers it sends back.
Totals per day and per brain are kept in memory/token_use.json, and each call
prints a line like "[tokens] Groq openai/gpt-oss-120b ~1,850 in, ~40 out (today ~52k)".
"Saved" counts requests answered with no model at all (a direct command or a
cached answer), with a rough guess of what each would have cost."""
import json
import os
import threading
import time
from datetime import date

import config
import stats_log
from quiet import quiet  # noqa: E402  (ignored errors, printed with HIKARI_DEBUG=1)

_lock = threading.Lock()
# A chat turn on a free model: prompt + trimmed tools + a few turns of history.
SAVED_GUESS = 2500
_current = None  # the request being answered now (for memory/requests.jsonl)
_marks = {}      # when this turn's stages happened (stats_log.ORDER), perf_counter seconds
_waiting = None  # a finished request still waiting for its first audio before it's written


def _path():
    return os.path.join(config.MEMORY_DIR, "token_use.json")


def _load():
    try:
        with open(_path(), encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(data):
    try:
        os.makedirs(config.MEMORY_DIR, exist_ok=True)
        days = sorted(data)[-30:]                 # a month is plenty
        tmp = _path() + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({d: data[d] for d in days}, f, indent=1)
        os.replace(tmp, _path())
    except OSError as exc:
        print("[tokens] couldn't save token use ({}: {})".format(type(exc).__name__, exc))


def estimate(chars: int) -> int:
    return max(0, int(chars) // 4)


def add(who: str, tokens_in: int, tokens_out: int, exact: bool = False):
    """Record one model call. Never raises."""
    try:
        with _lock:
            data = _load()
            day = data.setdefault(date.today().isoformat(), {"in": 0, "out": 0, "calls": 0, "saved": 0, "by": {}})
            day["in"] += tokens_in
            day["out"] += tokens_out
            day["calls"] += 1
            name = (who or "model").split(" ")[0]
            by = day.setdefault("by", {}).setdefault(name, [0, 0])
            by[0] += tokens_in
            by[1] += tokens_out
            if _current is not None:
                m = _current["models"].setdefault(who or "model", [0, 0])
                m[0] += tokens_in
                m[1] += tokens_out
            _save(data)
            total = day["in"] + day["out"]
        mark = "" if exact else "~"
        print(f"[tokens] {who} {mark}{tokens_in:,} in, {mark}{tokens_out:,} out (today ~{total / 1000:.0f}k)")
    except Exception as e:
        quiet("tokens", e)


def saved(why: str):
    """A request answered with no model at all."""
    try:
        with _lock:
            data = _load()
            day = data.setdefault(date.today().isoformat(), {"in": 0, "out": 0, "calls": 0, "saved": 0, "by": {}})
            day["saved"] = day.get("saved", 0) + 1
            if _current is not None:
                _current["nomodel"] = True
            _save(data)
        print(f"[tokens] no model needed ({why})")
    except Exception as e:
        quiet("tokens", e)


def today() -> dict:
    return _load().get(date.today().isoformat(), {})


def summary() -> str:
    """One line for the log at startup: yesterday's and today's use."""
    data = _load()
    out = []
    for d in sorted(data)[-2:]:
        x = data[d]
        out.append(f"{d}: ~{(x.get('in', 0) + x.get('out', 0)) / 1000:.0f}k tokens in {x.get('calls', 0)} calls, "
                   f"{x.get('saved', 0)} answered with no model")
    return "; ".join(out)


def requests_path():
    return os.path.join(config.MEMORY_DIR, "requests.jsonl")


def mark(stage: str):
    """A voice turn reached a stage ("speech_end", "stt", "first_text", "first_audio").
    speech_end starts a new turn. Never raises."""
    global _waiting
    try:
        now = time.perf_counter()
        if stage == "speech_end":
            _flush()
            _marks.clear()
        if stage not in _marks:
            _marks[stage] = now
        if stage == "first_audio" and _waiting is not None:
            _flush()
    except Exception as e:
        quiet("tokens", e)


def tool(name: str):
    """A tool ran for the current request (counted per tool on the Stats page)."""
    if _current is not None and name:
        _current.setdefault("tools", []).append(name)


def _flush():
    """Write the request that was waiting for its first audio (with whatever stages it got)."""
    global _waiting
    cur, _waiting = _waiting, None
    if cur is None:
        return
    st = stats_log.gaps(_marks)
    if st:
        cur["st"] = st
        if "reply" in st:
            print("[time] " + ", ".join("{} {:.1f}s".format(k, v / 1000) for k, v in st.items()))
    stats_log.record(requests_path(), cur)


def begin(question: str, device: str = "pc"):
    """A request starts: models used and tokens are added to it until end()."""
    global _current
    _current = {"t": time.time(), "dev": device, "q": (question or "")[:120], "models": {}}
    if device != "pc" or "first_audio" in _marks:
        _flush()
        _marks.clear()  # typed, phone, Telegram or hub: no stale voice stages from the last turn


def end():
    """The request is answered: one line in memory/requests.jsonl (the Stats page).
    A spoken PC turn waits for its first audio (mark("first_audio")) so the line has the timings."""
    global _current, _waiting
    cur, _current = _current, None
    if cur is None:
        return
    cur["ms"] = int((time.time() - cur["t"]) * 1000)
    if not cur["models"]:
        cur["nomodel"] = True
    _flush()
    _waiting = cur
    if "speech_end" not in _marks or "first_audio" in _marks:
        _flush()


def stats(days: int = 30) -> dict:
    return stats_log.summarize(stats_log.load(requests_path(), days))
