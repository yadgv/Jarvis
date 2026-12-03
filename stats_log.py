"""One line per request Hikari answers, for the Stats page (phone web app, /stats).

Shared by PC Hikari (brain/usage.py -> memory/requests.jsonl) and the room hub
(~/.jarvis-hub/requests.jsonl). Python 3.8, stdlib only (it runs on the Nano).

A line: {"t": unix time, "dev": "pc"|"hub"|"phone"|"telegram", "q": question (cut to 120),
         "models": {"name": [tokens in, tokens out]}, "ms": time to answer, "nomodel": true if no model}
"""
import json
import os
import re
import threading
import time
from collections import Counter
from datetime import datetime, timedelta

KEEP = 3000      # newest lines kept
_lock = threading.Lock()
_STOP = {"the", "a", "an", "please", "can", "you", "could", "hikari", "nour", "hey", "me", "my", "for", "to",
         "is", "what", "what's", "whats", "tell", "sir", "and", "now", "of", "it", "on", "in", "i", "do"}


def record(path, entry):
    """Append one request. Never raises."""
    try:
        line = json.dumps(entry, ensure_ascii=False)
        with _lock:
            os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
            with open(path, "a", encoding="utf-8") as f:
                f.write(line + "\n")
            if os.path.getsize(path) > KEEP * 400:
                with open(path, encoding="utf-8") as f:
                    lines = f.readlines()[-KEEP:]
                with open(path + ".tmp", "w", encoding="utf-8") as f:
                    f.writelines(lines)
                os.replace(path + ".tmp", path)
    except Exception as exc:
        print("[stats] couldn't write the stats log ({}: {})".format(type(exc).__name__, exc))


def load(path, days=30, now=None):
    since = (now or time.time()) - days * 86400
    out = []
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if isinstance(e, dict) and e.get("t", 0) >= since:
                    out.append(e)
    except OSError:
        pass
    return out


def _key(q):
    words = [w for w in re.findall(r"[a-z0-9']+", (q or "").lower()) if w not in _STOP]
    return " ".join(words[:6])


def _streak(day_names, today):
    """Days in a row, ending today (or yesterday), with at least one request."""
    have, n, d = set(day_names), 0, today
    if d.strftime("%Y-%m-%d") not in have:
        d -= timedelta(days=1)
    while d.strftime("%Y-%m-%d") in have:
        n, d = n + 1, d - timedelta(days=1)
    return n


def summarize(entries, top=10, now=None):
    """Everything the Stats page shows, from a list of lines."""
    days, models, devices, hours, faq, example = {}, Counter(), Counter(), [0] * 24, Counter(), {}
    model_tokens, model_ms, weekdays = Counter(), {}, [0] * 7
    tokens = nomodel = claude_reqs = 0
    slow, times = [], []
    for e in entries:
        when = datetime.fromtimestamp(e.get("t", 0))
        d = days.setdefault(when.strftime("%Y-%m-%d"), {"requests": 0, "tokens": 0, "claude": 0})
        d["requests"] += 1
        devices[e.get("dev", "pc")] += 1
        hours[when.hour] += 1
        weekdays[when.weekday()] += 1
        ms = int(e.get("ms", 0) or 0)
        times.append(ms)
        if any("claude" in name.lower() for name in (e.get("models") or {})):
            claude_reqs += 1
        for name, io in (e.get("models") or {}).items():
            n = sum(int(x) for x in io)
            d["tokens"] += n
            tokens += n
            models[name] += 1
            model_tokens[name] += n
            model_ms.setdefault(name, []).append(ms)
            if "claude" in name.lower():
                d["claude"] += n
        if e.get("nomodel"):
            nomodel += 1
        k = _key(e.get("q"))
        if k:
            faq[k] += 1
            example.setdefault(k, e.get("q"))
        slow.append((e.get("ms", 0), e.get("q", "")))
    slow.sort(reverse=True)
    times.sort()
    today = datetime.fromtimestamp(now or time.time())
    busiest = max(days.items(), key=lambda kv: kv[1]["requests"]) if days else None
    n = len(entries)
    return {
        "requests": n, "tokens": tokens, "no_model": nomodel,
        "today": days.get(today.strftime("%Y-%m-%d"), {}).get("requests", 0),
        "claude_requests": claude_reqs, "free_pct": round(100 * (n - claude_reqs) / n) if n else 100,
        "avg_ms": int(sum(times) / n) if n else 0, "median_ms": times[n // 2] if n else 0,
        "tokens_per_request": int(tokens / n) if n else 0,
        "active_days": len(days), "streak": _streak(days, today),
        "busiest_day": [busiest[0], busiest[1]["requests"]] if busiest else None,
        "model_tokens": model_tokens.most_common(),
        "model_speed": sorted([[k, int(sum(v) / len(v))] for k, v in model_ms.items()], key=lambda r: r[1]),
        "weekdays": weekdays,
        "days": [dict(day=k, **v) for k, v in sorted(days.items())],
        "models": models.most_common(), "devices": devices.most_common(), "hours": hours,
        "faq": [[example[k], n] for k, n in faq.most_common(top) if n > 1],
        "slowest": [[q, ms] for ms, q in slow[:5]],
    }


def merge(*entry_lists):
    out = [e for lst in entry_lists for e in lst]
    out.sort(key=lambda e: e.get("t", 0))
    return out
