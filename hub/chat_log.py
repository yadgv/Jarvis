"""Chat history (Dec 8, ziad): every question the hub answers and its reply, for the phone app's
History page and a downloadable file. One JSON line per turn in ~/.jarvis-hub/chat.jsonl:
{"t": unix time, "src": "voice"|"phone"|"telegram", "q": question, "a": reply, "detail": optional}. Newest KEEP lines kept.
Python 3.8, stdlib only. Never raises."""
import json
import os
import threading
import time
from datetime import datetime

KEEP = 5000
_lock = threading.Lock()


def record(path, q, a, src="voice", t=None, detail=None):
    """detail: optional longer text shown folded under the reply (the council's full debate)."""
    try:
        entry = {"t": round(t or time.time(), 1), "src": src, "q": str(q or "")[:2000], "a": str(a or "")[:4000]}
        if detail:
            entry["detail"] = str(detail)[:12000]
        line = json.dumps(entry, ensure_ascii=False)
        with _lock:
            os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
            with open(path, "a", encoding="utf-8") as f:
                f.write(line + "\n")
            if os.path.getsize(path) > KEEP * 600:
                with open(path, encoding="utf-8") as f:
                    lines = f.readlines()[-KEEP:]
                with open(path + ".tmp", "w", encoding="utf-8") as f:
                    f.writelines(lines)
                os.replace(path + ".tmp", path)
    except Exception as exc:
        print("[chat] couldn't write the chat log ({}: {})".format(type(exc).__name__, exc))


def load(path, days=7, now=None, query=""):
    """Turns from the last `days` days, oldest first; `query` keeps only turns that contain it."""
    since = (now or time.time()) - days * 86400
    query = (query or "").lower().strip()
    out = []
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(e, dict) or e.get("t", 0) < since:
                    continue
                if query and query not in (e.get("q", "") + " " + e.get("a", "")).lower():
                    continue
                out.append(e)
    except OSError:
        pass
    return out


def as_text(turns):
    """Plain-text transcript for the download."""
    lines, day = [], None
    for e in turns:
        d = datetime.fromtimestamp(e.get("t", 0))
        if d.date() != day:
            day = d.date()
            lines += ["", "== " + d.strftime("%A, %B %d, %Y") + " =="]
        lines.append("[{}] You ({}): {}".format(d.strftime("%H:%M"), e.get("src", "voice"), e.get("q", "")))
        lines.append("        Hikari: {}".format(e.get("a", "")))
        if e.get("detail"):
            lines.append("        " + e["detail"].replace("\n", "\n        "))
    return ("Hikari chat history\n" + "\n".join(lines)).strip() + "\n"
