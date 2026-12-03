"""Hikari suggests upgrades to himself, once a week, with free models only.

Every SELF_SUGGEST_DAY at SELF_SUGGEST_HOUR (or at the next start if that was missed) he looks at:
  - his last week of requests (memory/requests.jsonl via stats_log): repeated asks, ones no model answered
  - open items in the vault's Known issues
  - new and popular voice-assistant repos on GitHub (public search API, no key)
and asks a free model (Groq and the other free providers, never Claude) for up to SELF_SUGGEST_MAX
new ideas. Ideas already built (vault Skills list), dropped (Decisions log) or suggested before are skipped.

Ideas go in the vault note Hikari/00 Inbox/Suggestions.md, one table row each, with a status
(new / yes / no / built) that Claude scans when deciding what to build. The top 3 are sent to his
phone in one Telegram message; he answers "yes 2" or "no 1" to set the status. A "yes" only marks the
idea: nothing is built until he starts a thread with Claude.

State in memory/self_suggest.json: {"last": unix time of the last run}.
"""
import json
import os
import re
import sys
import threading
import time
from datetime import datetime, timedelta

if __name__ == "__main__":  # run straight from the file (VS Code's Run button): find config.py etc.
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config  # noqa: E402
from brain import memory  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VAULT = os.path.join(ROOT, "Hikari")
NOTE = os.path.join(VAULT, "00 Inbox", "Suggestions.md")
STATE = "self_suggest.json"
STATUSES = ("new", "yes", "no", "built")
CHECK_EVERY = 3600  # seconds
GITHUB = "https://api.github.com/search/repositories"
_lock = threading.Lock()
_started = False

HEADER = """---
type: plan
tags: [plan, suggestions]
summary: "Ideas Hikari suggests for himself each week; status new/yes/no/built. Claude: build only 'yes' rows"
updated: {date}
---
# Suggestions

Written by [[skills-self_suggest]] every week (free models only). ziad sets the status by
answering "yes 2" / "no 2" on Telegram, or by editing the table. Claude: look at `yes` rows
(then `new`), and set a row to `built` once it is merged.

| # | Date | Idea | Why | Effort | Status |
|---|---|---|---|---|---|
"""

PROMPT = """You plan upgrades for Hikari, a personal voice assistant (Windows PC + a Jetson Nano room hub,
Telegram and a phone web app). From the evidence below, suggest up to {n} NEW features or fixes that
would help ziad the most. Rules:
- Base each one on the evidence (his requests, open issues, or a repo idea), and say which.
- Skip anything in "Already has", "Dropped" or "Already suggested", even if worded differently.
- Small, concrete ideas Hikari could really do. No paid services.
Answer with one line per idea and nothing else, exactly:
title | why (one short sentence with the evidence) | S or M or L"""

# Feature freeze (Dec 3, C5 in Issues and fix plan): while config.SELF_SUGGEST_FIXES_ONLY is on
# (default), he suggests only fixes from his open issues and his week, never new features.
FIXES_PROMPT = """You plan FIXES for Hikari, a personal voice assistant (Windows PC + a Jetson Nano room hub,
Telegram and a phone web app). New features are frozen until what exists is reliable. From the
evidence below, suggest up to {n} fixes that would help ziad the most. Rules:
- Only fixes or reliability work for things Hikari already does: open issues, slow answers,
  repeated asks that went wrong. No new features, skills or integrations.
- Base each one on the evidence and say which. Skip anything in "Already suggested".
Answer with one line per fix and nothing else, exactly:
title | why (one short sentence with the evidence) | S or M or L"""


def fixes_only():
    return bool(getattr(config, "SELF_SUGGEST_FIXES_ONLY", True))


# ---------- the suggestions note ----------

def _cell(text):
    return re.sub(r"\s+", " ", str(text or "")).replace("|", "/").strip()


def read_rows(path=None):
    """The table rows: [{"id", "date", "idea", "why", "effort", "status"}]."""
    rows = []
    try:
        with open(path or NOTE, encoding="utf-8") as f:
            for line in f:
                cells = [c.strip() for c in line.strip().strip("|").split("|")]
                if len(cells) == 6 and cells[0].isdigit():
                    rows.append(dict(zip(("id", "date", "idea", "why", "effort", "status"), cells), id=int(cells[0])))
    except OSError:
        pass
    return rows


def write_rows(rows, path=None, today=None):
    path = path or NOTE
    os.makedirs(os.path.dirname(path), exist_ok=True)
    body = HEADER.format(date=today or datetime.now().strftime("%Y-%m-%d"))
    body += "".join(f"| {r['id']} | {r['date']} | {_cell(r['idea'])} | {_cell(r['why'])} | {r['effort']} | "
                    f"{r['status']} |\n" for r in rows)
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        f.write(body)
    os.replace(path + ".tmp", path)


def set_status(n, status, path=None):
    """Change one row's status. Returns the idea's title, or None if there is no such row."""
    if status not in STATUSES:
        return None
    with _lock:
        rows = read_rows(path)
        for r in rows:
            if r["id"] == n:
                r["status"] = status
                write_rows(rows, path)
                return r["idea"]
    return None


_REPLY = re.compile(r"^\s*(yes|no|built)\s*#?\s*(\d+)\s*$", re.I)


def handle_reply(text, path=None):
    """ "yes 2" / "no 1" from his phone. Returns the reply to send, or None if it isn't one."""
    m = _REPLY.match(text or "")
    if not m:
        return None
    status, n = m.group(1).lower(), int(m.group(2))
    idea = set_status(n, status, path)
    if idea is None:
        return f"I don't have a suggestion number {n}."
    return {"yes": f"Marked #{n} ({idea}) as yes. Claude will pick it up when you start a thread.",
            "no": f"Dropped #{n} ({idea}). I won't suggest it again.",
            "built": f"Marked #{n} ({idea}) as built."}[status]


# ---------- what he looks at ----------

def _vault_lines(rel, pattern):
    try:
        with open(os.path.join(VAULT, rel), encoding="utf-8") as f:
            return [m.group(1).strip() for m in (re.match(pattern, ln) for ln in f) if m]
    except OSError:
        return []


def known_skills():
    return _vault_lines("Skills.md", r"^- \[\[[^\]]+\]\]:?\s*(.+)$")


def decisions():
    return _vault_lines(os.path.join("40 Decisions", "Decisions log.md"), r"^\| \d{4}-\d\d-\d\d \| (.+?) \|\s*$")


def open_issues():
    return _vault_lines(os.path.join("40 Decisions", "Known issues.md"), r"^- \[ \] (.+)$")


def usage(now=None):
    """Lines about his last week: repeated asks, and how many needed no model."""
    import stats_log
    from brain import usage as usage_log
    s = stats_log.summarize(stats_log.load(usage_log.requests_path(), days=7, now=now.timestamp() if now else None))
    out = [f"{s['requests']} requests this week"]
    out += [f"asked {n}x: {q}" for q, n in s["faq"]]
    out += [f"slow ({ms} ms): {q}" for q, ms in s["slowest"][:3]]
    return out


def github_ideas(get=None, now=None):
    """New or popular voice-assistant repos: "name: description (stars)". Never raises."""
    try:
        import requests
        get = get or requests.get
        since = ((now or datetime.now()) - timedelta(days=30)).strftime("%Y-%m-%d")
        out = []
        for q in (f"voice assistant pushed:>{since} stars:>200", f"ai assistant created:>{since}"):
            r = get(GITHUB, params={"q": q, "sort": "stars", "per_page": 6}, timeout=10,
                    headers={"Accept": "application/vnd.github+json"})
            for it in (r.json() or {}).get("items", []):
                out.append(f"{it.get('full_name')}: {_cell(it.get('description'))[:140]} "
                           f"({it.get('stargazers_count', 0)} stars)")
        return out
    except Exception as e:
        print(f"[suggest] GitHub search skipped ({type(e).__name__})")
        return []


# ---------- making ideas ----------

def _words(text):
    return {w for w in re.findall(r"[a-z0-9]+", (text or "").lower()) if len(w) > 3}


def is_duplicate(title, others):
    """True if most of the title's words are already in one of the others."""
    w = _words(title)
    if not w:
        return True
    return any(len(w & _words(o)) >= max(2, (len(w) * 2 + 2) // 3) for o in others)


def parse(text, limit):
    ideas = []
    for line in (text or "").splitlines():
        parts = [p.strip(" -*•\t") for p in line.split("|")]
        if len(parts) >= 3 and parts[0] and parts[1]:
            effort = parts[2][:1].upper() if parts[2][:1].upper() in "SML" else "M"
            ideas.append({"idea": parts[0][:80], "why": parts[1][:200], "effort": effort})
    return ideas[:limit]


def evidence(now=None, get=None):
    repos = [] if fixes_only() else github_ideas(get, now)  # no feature ideas during the freeze
    return {"usage": usage(now), "issues": open_issues(), "repos": repos}


def think(ev, rows, complete=None):
    """Ask a free model. complete: llm.complete-like function (tests pass a fake)."""
    if complete is None:
        from brain import llm

        def complete(system, user, max_tokens):
            return llm.complete(system, user, max_tokens=max_tokens, small=False, free_only=True)
    skills, dropped = known_skills(), decisions()
    past = [r["idea"] for r in rows]
    user = "\n".join(
        ["His week:"] + [f"- {x}" for x in ev["usage"]]
        + ["Open issues:"] + [f"- {x}" for x in ev["issues"]]
        + ["Repos on GitHub:"] + [f"- {x}" for x in ev["repos"]]
        + ["Already has:"] + [f"- {x}" for x in skills]
        + ["Dropped:"] + [f"- {x}" for x in dropped]
        + ["Already suggested:"] + [f"- {x}" for x in past])
    n = getattr(config, "SELF_SUGGEST_MAX", 5)
    prompt = FIXES_PROMPT if fixes_only() else PROMPT
    ideas = parse(complete(prompt.format(n=n), user, 600), n + 3)
    out = []
    for i in ideas:
        if not is_duplicate(i["idea"], past + skills + dropped + [o["idea"] for o in out]):
            out.append(i)
    return out[:n]


def run(now=None, complete=None, get=None, notify=None, path=None):
    """One round: gather, think, save to the note, send the top 3. Returns the new rows."""
    now = now or datetime.now()
    with _lock:
        rows = read_rows(path)
    ideas = think(evidence(now, get), rows, complete)
    with _lock:
        rows = read_rows(path)
        n = max([r["id"] for r in rows] or [0])
        new = []
        for i in ideas:
            n += 1
            new.append(dict(i, id=n, date=now.strftime("%Y-%m-%d"), status="new"))
        if new:
            write_rows(rows + new, path, today=now.strftime("%Y-%m-%d"))
    if new:
        if notify is None:
            import telegram_bot
            notify = telegram_bot.notify
        lines = [f"#{r['id']} {r['idea']}: {r['why']}" for r in new[:3]]
        more = f"\n(+{len(new) - 3} more in Suggestions.md)" if len(new) > 3 else ""
        notify(("Fixes I could make this week:\n" if fixes_only() else "Ideas for upgrading myself this week:\n") + "\n".join(lines) + more
               + "\nReply 'yes 2' or 'no 2' to keep or drop one.")
    print(f"[suggest] {len(new)} new idea(s)")
    return new


def due(last, now=None):
    """Sunday-evening style schedule; a missed week runs at the next check."""
    now = now or datetime.now()
    if not last:
        return now.weekday() == getattr(config, "SELF_SUGGEST_DAY", 6) and now.hour >= config.SELF_SUGGEST_HOUR
    gap = now.timestamp() - last
    if gap > 8 * 86400:
        return True
    return gap > 6 * 86400 and now.weekday() == config.SELF_SUGGEST_DAY and now.hour >= config.SELF_SUGGEST_HOUR


def start():
    """Background weekly loop (main.py calls this)."""
    global _started
    if _started or not getattr(config, "SELF_SUGGEST", True):
        return
    _started = True

    def loop():
        while True:
            try:
                state = memory._read(STATE, {})
                if due(state.get("last")):
                    run()
                    memory._write(STATE, {"last": time.time()})
            except Exception as e:
                print(f"[suggest] weekly ideas failed: {type(e).__name__}: {e}")
            time.sleep(CHECK_EVERY)
    threading.Thread(target=loop, daemon=True, name="self-suggest").start()


if __name__ == "__main__":  # python -m skills.self_suggest : run one round now
    print(json.dumps(run(), indent=1))
