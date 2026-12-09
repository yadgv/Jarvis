"""Hikari's mind: a long-term memory he keeps himself, and a background thinker that tends it.

ziad, Dec 9: "something similar to a human brain where he can store ideas or run tasks in the background
for a while ... a huge storage of things that a local model can go through all the time to make sure
everything is going well."

Design (from A-MEM's linked Zettelkasten notes, Letta's "sleep-time" background passes and the
episodic -> semantic consolidation idea in recent agent-memory papers), cut down for a Jetson Nano 2GB:

- The store is plain Obsidian-style markdown: one note per idea / task / fact / person / insight / problem,
  plus a journal note per day and device (what was said, short). Frontmatter holds the fields, the body
  holds the text, and a `Related: [[...]]` line holds the links, so the folder opens as an Obsidian vault.
  PC: memory/mind/. Hub: ~/.jarvis-hub/mind/.
- The index is in memory: word sets per note, rare words weighted higher (no model needed), one hop of
  link "activation" (a note linked to a strong match comes up too), a little recency. Optional
  embeddings (`embed`, PC Ollama) are blended in when there are vectors.
- recall(text): the few notes that matter for what he just said, for the prompt (working memory).
- Background tasks that run for hours or days: `think` (the local model thinks one step further every few
  hours, then sums up), `watch` (a web page, read-only, tells him when it changes), `remind` (at a time).
  Tasks only write notes and tell him things. A task whose text hits agency.py's hard limits (money,
  deleting, passwords...) is kept as a note but never run.
- The idle thinker (sleep_pass, every 30 min; a deep pass at night): turns yesterday's journal into facts,
  ideas and todos (local model), merges duplicates, links related notes, brings back ideas left alone for
  two weeks, flags overdue / failed tasks and problems that the host's checks report (each said once),
  writes a daily review (deep pass, local model) and a Today.md dashboard.
- Sync PC <-> hub: every note carries `stamp` (last change, epoch); newer wins. Deletes are tombstones.

Free / local only: `think` is whatever the host passes (helper Nano llama.cpp or Ollama first).
Python 3.8, stdlib only (the Nanos run it). requests is used for `watch` if it's there.
"""
import hashlib
import json
import math
import os
import re
import threading
import time
from datetime import datetime, timedelta

KINDS = {"idea": "Ideas", "task": "Tasks", "fact": "Facts", "person": "People", "insight": "Insights",
         "problem": "Problems", "journal": "Journal"}
OPEN = ("todo", "running", "waiting")
STALE_DAYS = 14
THINK_EVERY = 30 * 60        # light pass
TICK = 60                    # background tasks
DEEP_HOUR = int(os.getenv("MIND_DEEP_HOUR", "3"))
MAX_FAILS = 3
TOMBSTONE_DAYS = 30
JOURNAL_CHARS = 240
WATCH_BYTES = 500000
DUP = 0.8                    # word overlap that counts as the same note
LINK_MIN = 0.12
_STOP = set(
    "a an the and or of to in on for with from by is are was were be been being i me my mine we our you your "
    "it its this that these those they them their what which who when where why how do does did have has had "
    "can could would should will may about at as not no yes please tell say know remember recall he his him "
    "sir hikari nour ziad just also then now any some all much many get got want wants need needs like".split())
# agency.py's hard limits (money, deleting, secrets), copied exactly (tests/test_mind.py keeps them equal), so a
# task can never be run on them. Copied, not imported: the PC doesn't load hub/ code.
HARD_NO = re.compile(
    r"\$\s?\d|\b\d+(?:\.\d\d)?\s?(?:dollars|bucks|cad|usd)\b|\b(?:pay|paying|paid|payment|purchase|buy|buying|"
    r"checkout|check out|order(?:ing)?|subscribe to|upgrade (?:my|the) plan|donat\w*|transfer|e-?transfer|"
    r"wire|invoice|refund|credit card|card number|cvv|bank|crypto|bitcoin|tip)\b|"
    r"\b(?:delete|deleting|remove (?:all|every)|erase|wipe|format|cancel (?:my|the) (?:account|subscription|"
    r"order|membership)|close (?:my|the) account|uninstall|rm -rf|factory reset)\b|"
    r"\b(?:password|passcode|api key|apikey|token|secret|\.env\b|keys\.env|config\.py|2fa|one-time code|"
    r"verification code|ssn|sin number|social insurance)\b", re.I)


def _stem(w):
    return w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith(("ss", "us", "is")) else w


def words(text):
    """Content words, plurals folded ("plants" = "plant")."""
    return {_stem(w) for w in re.findall(r"[^\W_]+", (text or "").casefold()) if w not in _STOP and len(w) > 1}


def overlap(a, b):
    return len(a & b) / float(len(a | b)) if a and b else 0.0


def slug(text, n=48):
    s = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")[:n].strip("-")
    return s or "note"


def _iso(t):
    return datetime.fromtimestamp(t).strftime("%Y-%m-%d %H:%M")


def _val(v):
    """Frontmatter value -> python (only what this module writes: str, number, bool, [list])."""
    v = v.strip()
    if v.startswith("[") and v.endswith("]"):
        return [x.strip().strip("\"'") for x in v[1:-1].split(",") if x.strip()]
    if v in ("true", "false"):
        return v == "true"
    try:
        return int(v) if re.match(r"^-?\d+$", v) else float(v) if re.match(r"^-?\d+\.\d+$", v) else v.strip("\"")
    except ValueError:
        return v


def _show(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(str(x).replace(",", " ") for x in v) + "]"
    if isinstance(v, float):
        return "{:.3f}".format(v)
    s = str(v).replace("\n", " ")
    return '"' + s.replace('"', "'") + '"' if re.search(r"[:#\[\]]", s) else s


RELATED = re.compile(r"\n*Related: .*$", re.S)


def parse_note(text):
    """Markdown with frontmatter -> note dict (fields + "body"), or None."""
    m = re.match(r"^---\n(.*?)\n---\n?(.*)$", text or "", re.S)
    if not m:
        return None
    note = {}
    for line in m.group(1).splitlines():
        k, sep, v = line.partition(":")
        if sep and k.strip():
            note[k.strip()] = _val(v)
    for k in ("id", "kind", "title", "status", "host", "source", "job", "url", "runner", "due"):
        if k in note and not isinstance(note[k], str):
            note[k] = str(note[k]).lower() if isinstance(note[k], bool) else str(note[k])
    note["body"] = RELATED.sub("", m.group(2)).strip()
    note.setdefault("links", [])
    if not isinstance(note["links"], list):
        note["links"] = []
    return note if note.get("id") and note.get("kind") else None


FIELDS = ("id", "kind", "title", "status", "created", "updated", "stamp", "host", "source", "due", "job", "every",
          "passes", "runs", "next", "runner", "fails", "url", "tags", "links", "consolidated", "hash")


def render_note(note):
    lines = ["---"]
    for k in FIELDS + tuple(sorted(k for k in note if k not in FIELDS and k != "body")):
        if k in note and note[k] not in (None, "", []):
            lines.append("{}: {}".format(k, _show(note[k])))
    lines.append("---")
    out = "\n".join(lines) + "\n# " + str(note.get("title", "")) + "\n\n" + (note.get("body") or "").strip() + "\n"
    if note.get("links"):
        out += "\nRelated: " + ", ".join("[[{}]]".format(x) for x in note["links"]) + "\n"
    return out


def _strip_title(note):
    body = note.get("body") or ""
    head = "# " + str(note.get("title", ""))
    if body.startswith(head):
        note["body"] = body[len(head):].strip()
    return note


class Mind:
    """host: "pc" or "hub". think(system, user) -> text or None (local/free model). embed(text) -> [floats] or
    None. notify(key, text): tell him (once per key; the host decides speaker / phone / quiet hours).
    checks: functions returning a list of problem strings ("the helper Nano has been down for 2 hours")."""

    def __init__(self, root, host="pc", think=None, embed=None, notify=None, log=print, clock=time.time,
                 fetch=None, checks=(), primary=True):
        self.root, self.host, self.think, self.embed = root, host, think, embed
        self._primary = primary
        self._notify = notify or (lambda key, text: None)
        self.log, self.clock, self.fetch = log, clock, fetch
        self.checks = list(checks)
        self.lock = threading.RLock()
        self.notes, self.paths, self._words, self.vectors, self.mtimes = {}, {}, {}, {}, {}
        self.state = self._read_json("state.json", {})
        self.load()

    def notify(self, key, text):
        """Tell him. A host that says False (quiet hours, muted) gets it again on a later pass (up to 3 days)."""
        try:
            ok = self._notify(key, text)
        except Exception as e:  # noqa: BLE001
            self.log("[mind] couldn't tell him: {}".format(e))
            ok = False
        with self.lock:
            pending = self.state.setdefault("pending", {})
            if ok is False:
                pending.setdefault(key, [text, self.clock()])
            else:
                pending.pop(key, None)

    def _retry_pending(self, now):
        for key, (text, since) in list(self.state.get("pending", {}).items()):
            if now - since > 3 * 86400:
                self.state["pending"].pop(key, None)
            elif since < now:  # not the ones that just failed this pass
                self.notify(key, text)

    def primary(self):
        """The device that runs background jobs and brings back old ideas (the always-on hub when there is
        one), so the PC and the hub never both do it."""
        return bool(self._primary() if callable(self._primary) else self._primary)

    # ---------- files ----------
    def _read_json(self, name, default):
        try:
            with open(os.path.join(self.root, name), encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return default

    def _write_json(self, name, data):
        os.makedirs(self.root, exist_ok=True)
        path = os.path.join(self.root, name)
        with open(path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        os.replace(path + ".tmp", path)

    def save_state(self):
        with self.lock:
            self._write_json("state.json", self.state)

    def load(self):
        with self.lock:
            self.notes, self.paths, self._words = {}, {}, {}
            for folder in KINDS.values():
                d = os.path.join(self.root, folder)
                for name in (os.listdir(d) if os.path.isdir(d) else ()):
                    if not name.endswith(".md"):
                        continue
                    try:
                        with open(os.path.join(d, name), encoding="utf-8") as f:
                            note = parse_note(f.read())
                    except OSError:
                        continue
                    if note:
                        _strip_title(note)
                        path = os.path.join(d, name)
                        self.notes[note["id"]], self.paths[note["id"]] = note, path
                        self._words[note["id"]] = self._terms(note)
                        self.mtimes[note["id"]] = _mtime(path)
            self.vectors = self._read_json("vectors.json", {})

    def rescan(self):
        """Pick up his own edits in Obsidian: a changed note is re-read (and gets a new stamp, so it syncs);
        a new .md he wrote himself in a kind folder (no frontmatter) becomes a note. Returns how many."""
        found = 0
        with self.lock:
            known = {p: i for i, p in self.paths.items()}
            for kind, folder in KINDS.items():
                d = os.path.join(self.root, folder)
                for name in (sorted(os.listdir(d)) if os.path.isdir(d) else ()):
                    path = os.path.join(d, name)
                    if not name.endswith(".md"):
                        continue
                    nid = known.get(path)
                    if nid and self.mtimes.get(nid) == _mtime(path):
                        continue
                    try:
                        with open(path, encoding="utf-8") as f:
                            text = f.read()
                    except OSError:
                        continue
                    note = parse_note(text)
                    if note:
                        _strip_title(note)
                    else:  # his own note: title from the first heading or the file name
                        head = re.match(r"^\s*#\s+(.+)", text)
                        title = head.group(1).strip() if head else name[:-3]
                        note = {"id": nid or "{}-{}".format(kind, slug(name[:-3], 40)), "kind": kind, "title": title,
                                "body": text[head.end():].strip() if head else text.strip(), "created": _iso(self.clock()),
                                "host": self.host, "source": "obsidian", "links": []}
                        if kind == "task":
                            note["status"] = "todo"
                    if nid and nid != note["id"]:
                        note["id"] = nid
                    self.paths[note["id"]] = path
                    self._save(self._touch(note))
                    found += 1
        return found

    def _terms(self, note):
        return words("{} {} {}".format(note.get("title", ""), note.get("body", ""), " ".join(note.get("tags") or [])))

    def _save(self, note):
        """Write one note (atomic) and re-index it."""
        path = self.paths.get(note["id"]) or os.path.join(self.root, KINDS.get(note["kind"], "Ideas"),
                                                         note["id"] + ".md")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path + ".tmp", "w", encoding="utf-8") as f:
            f.write(render_note(note))
        os.replace(path + ".tmp", path)
        self.mtimes[note["id"]] = _mtime(path)
        self.notes[note["id"]], self.paths[note["id"]] = note, path
        self._words[note["id"]] = self._terms(note)

    def _touch(self, note, now=None):
        now = self.clock() if now is None else now
        note["stamp"] = max(now, float(note.get("stamp") or 0) + 0.001)
        note["updated"] = _iso(now)
        return note

    # ---------- notes ----------
    def live(self, kind=None):
        with self.lock:
            return [n for n in list(self.notes.values()) if n.get("status") != "deleted" and (kind is None or n["kind"] == kind)]

    def find_same(self, kind, title, body=""):
        w = words(title)
        best, score = None, 0.0
        for n in self.live(kind):
            s = overlap(w, words(n.get("title", "")))
            if s > score:
                best, score = n, s
        return best if score >= DUP else None

    def add(self, kind, title, body="", source=None, **fields):
        """Save a note (or fold it into the same one if it's already there). Returns the note."""
        title = re.sub(r"\s+", " ", (title or "").strip())[:120]
        if kind not in KINDS or not title:
            return None
        with self.lock:
            same = self.find_same(kind, title, body) if kind != "journal" else None
            if same:
                if body and body.strip() not in (same.get("body") or ""):
                    same["body"] = ((same.get("body") or "") + "\n\n" + body.strip()).strip()
                same.update({k: v for k, v in fields.items() if v not in (None, "")})
                self._save(self._touch(same))
                return same
            now = self.clock()
            nid = "{}-{}-{}".format(kind, slug(title, 40), hashlib.sha1("{}{}{}".format(
                title, now, self.host).encode()).hexdigest()[:5])
            note = {"id": nid, "kind": kind, "title": title, "body": (body or "").strip(), "created": _iso(now),
                    "host": self.host, "source": source or self.host, "links": []}
            if kind == "task":
                note["status"] = "todo"
            note.update({k: v for k, v in fields.items() if v not in (None, "")})
            if kind == "task" and note.get("job") and risky(title, body):
                note["job"], note["status"] = None, "waiting"
                note["body"] = (note["body"] + "\n\n(Not run on my own: it touches money, deleting or "
                                "passwords. That's his call.)").strip()
            self._save(self._touch(note, now))
            return note

    def update(self, nid, **fields):
        with self.lock:
            note = self.notes.get(nid)
            if not note:
                return None
            note.update(fields)
            self._save(self._touch(note))
            return note

    def log_to(self, nid, line):
        with self.lock:
            note = self.notes.get(nid)
            if not note:
                return None
            note["body"] = ((note.get("body") or "") + "\n- {} {}".format(_iso(self.clock()), line.strip())).strip()
            self._save(self._touch(note))
            return note

    def forget(self, nid):
        """A tombstone (so the other device forgets it too on sync)."""
        return self.update(nid, status="deleted")

    # ---------- search / recall ----------
    def search(self, query, k=5, kinds=None, now=None):
        now = self.clock() if now is None else now
        with self.lock:
            q = words(query)
            pool = [n for n in self.live() if (kinds is None or n["kind"] in kinds) and n["kind"] != "journal"]
            if not q or not pool:
                return []
            df = {}
            for n in pool:
                for t in self._words.get(n["id"], ()):
                    df[t] = df.get(t, 0) + 1
            score = {}
            for n in pool:
                hit = q & self._words.get(n["id"], set())
                if hit:
                    s = sum(math.log(1 + len(pool) / float(df[t])) for t in hit)
                    s += 0.3 * math.exp(-(now - float(n.get("stamp") or 0)) / (30 * 86400.0))
                    score[n["id"]] = s
            qv = self._vector_of(query)
            if qv:
                for n in pool:
                    v = (self.vectors.get(n["id"]) or [None, None])[1]
                    c = _cos(qv, v) if v else 0
                    if c > 0.5:
                        score[n["id"]] = score.get(n["id"], 0) + 3 * (c - 0.5)
            for nid, s in list(score.items()):  # one hop of activation along links
                for other in self.notes[nid].get("links") or ():
                    if other in self.notes and self.notes[other].get("status") != "deleted" and \
                            (kinds is None or self.notes[other]["kind"] in kinds):
                        score[other] = score.get(other, 0) + 0.25 * s
            ranked = sorted(score, key=lambda i: -score[i])[:k]
            return [self.notes[i] for i in ranked]

    def _vector_of(self, text):
        if not self.embed:
            return None
        try:
            return self.embed(text)
        except Exception:  # noqa: BLE001  (embeddings are a bonus; words still work)
            return None

    def recall(self, text, k=5):
        """Short lines for the prompt: what his memory holds about what he just said."""
        out = []
        for n in self.search(text, k=k):
            body = re.sub(r"\s+", " ", n.get("body") or "")[:140]
            status = " ({})".format(n["status"]) if n["kind"] == "task" and n.get("status") else ""
            out.append("[{}{}] {}{}".format(n["kind"], status, n["title"], ": " + body if body else ""))
            with self.lock:
                self.state.setdefault("seen", {})[n["id"]] = self.clock()
        return out

    # ---------- journal (episodes) ----------
    def episode(self, said, reply, src="voice"):
        """One exchange into today's journal note for this device."""
        said = re.sub(r"\s+", " ", said or "").strip()
        if not said or said.startswith("["):
            return None
        now = self.clock()
        day = datetime.fromtimestamp(now).strftime("%Y-%m-%d")
        nid = "journal-{}-{}".format(day, self.host)
        line = "- {} ({}) he: {} | me: {}".format(datetime.fromtimestamp(now).strftime("%H:%M"), src,
                                                 said[:JOURNAL_CHARS], re.sub(r"\s+", " ", reply or "")[:JOURNAL_CHARS])
        with self.lock:
            note = self.notes.get(nid) or {"id": nid, "kind": "journal", "title": "Journal {} ({})".format(day, self.host),
                                           "body": "", "created": _iso(now), "host": self.host, "links": []}
            note["body"] = ((note.get("body") or "") + "\n" + line).strip()
            note["consolidated"] = False
            self._save(self._touch(note, now))
        return note

    # ---------- background tasks ----------
    def add_task(self, title, job=None, every_hours=None, passes=None, due=None, url=None, body=""):
        """job: None (a todo for him), "think", "watch", "remind". due: epoch."""
        now = self.clock()
        fields = {"job": job, "runner": (self.host if self.primary() else "hub") if job else None}
        if job == "think":
            fields.update(every=float(every_hours or 4), passes=int(passes or 6), runs=0, next=now + 60)
        elif job == "watch":
            fields.update(every=float(every_hours or 6), url=url, runs=0, next=now + 60)
        elif job == "remind":
            fields.update(next=float(due or now))
        if due:
            fields["due"] = _iso(due)
        return self.add("task", title, body, **fields)

    def tick(self, now=None):
        """Run the background tasks that are due. Returns how many ran."""
        now = self.clock() if now is None else now
        ran = 0
        for n in list(self.live("task")):
            if n.get("status") not in ("todo", "running") or not n.get("job") or float(n.get("next") or 0) > now:
                continue
            if n.get("runner", n.get("host")) != self.host:
                continue  # the other device runs it
            try:
                if risky(n["title"], n.get("body")):
                    self.update(n["id"], status="waiting", job=None)
                    continue
                ran += 1
                getattr(self, "_job_" + str(n["job"]))(n, now)
                if n.get("fails"):
                    self.update(n["id"], fails=0)
            except Exception as e:  # noqa: BLE001  (one bad task never stops the others)
                fails = int(n.get("fails") or 0) + 1
                self.log("[mind] task '{}' failed ({}): {}".format(n["title"], fails, e))
                if fails >= MAX_FAILS:
                    self.update(n["id"], status="failed", fails=fails)
                    self.log_to(n["id"], "gave up after {} tries: {}".format(fails, str(e)[:120]))
                else:
                    self.update(n["id"], fails=fails, next=now + 600 * fails)
        return ran

    def _job_remind(self, n, now):
        self.notify("mind-remind-" + n["id"], "Reminder, sir: " + n["title"])
        self.update(n["id"], status="done")

    def _job_think(self, n, now):
        if not self.think:
            self.update(n["id"], next=now + 3600)  # no local model right now: try again in an hour
            return
        related = "\n".join("- " + x for x in self.recall(n["title"] + " " + (n.get("body") or "")[:300], k=4)
                            if not x.endswith(n["title"]))
        runs = int(n.get("runs") or 0) + 1
        last = runs >= int(n.get("passes") or 6)
        system = ("You are the quiet background thinking of Hikari, a personal assistant, working on one of "
                  "Ziad's ideas or tasks over several days. " +
                  ("This is the last pass: sum up the useful conclusions and next steps in 3-5 short lines."
                   if last else "Think one step further than the notes so far: 2-4 short new points (next steps, "
                                "risks, open questions). Don't repeat earlier points. No intro."))
        user = "Topic: {}\n\nNotes so far:\n{}\n\nRelated things he has saved:\n{}".format(
            n["title"], (n.get("body") or "(none)")[-2500:], related or "(none)")
        text = (self.think(system, user) or "").strip()
        if not text:
            raise RuntimeError("the local model gave no answer")
        self.log_to(n["id"], ("Summary: " if last else "Pass {}: ".format(runs)) + text[:900])
        if last:
            self.update(n["id"], status="done", runs=runs)
            self.add("insight", "Thought through: " + n["title"], text[:1200], source="thinker", links=[n["id"]])
            self.notify("mind-done-" + n["id"], "I've finished thinking about {}, sir. Want the summary?".format(
                n["title"]))
        else:
            self.update(n["id"], status="running", runs=runs, next=now + float(n.get("every") or 4) * 3600)

    def _job_watch(self, n, now):
        url = str(n.get("url") or "")
        if not re.match(r"^https?://", url):
            raise ValueError("no web address to watch")
        text = (self.fetch or _fetch)(url)
        digest = hashlib.sha1(text.encode("utf-8", "ignore")).hexdigest()[:16]
        runs = int(n.get("runs") or 0) + 1
        if n.get("hash") and digest != n.get("hash"):
            self.log_to(n["id"], "the page changed")
            self.notify("mind-watch-{}-{}".format(n["id"], digest), "The page you asked me to watch changed, sir: "
                        + n["title"])
        self.update(n["id"], hash=digest, runs=runs, status="running", next=now + float(n.get("every") or 6) * 3600)

    # ---------- the idle thinker ----------
    def sleep_pass(self, deep=False, now=None):
        """Tend the memory. Returns a dict of what it did (for the log and tests)."""
        now = self.clock() if now is None else now
        did = {"consolidated": 0, "merged": 0, "linked": 0, "stale": [], "problems": [], "review": False}
        since = float(self.state.get("last_pass") or 0)
        self.rescan()
        # The model is slow (minutes on a Nano): those steps take the lock only to save, so replies
        # (recall / journal) never wait on them.
        did["consolidated"] = self._consolidate(now, everything=deep)
        problems = self._problems_found(now)
        with self.lock:
            did["merged"] = self._merge_duplicates(since)
            did["linked"] = self._link(since)
            stale = self._resurface(now)
            did["problems"], tell = self._problems(now, problems)
            if deep:
                self._purge(now)
        did["stale"] = [n["title"] for n in stale]
        if stale and now - float(self.state.get("resurfaced_at") or 0) > 86400:  # one old idea a day at most
            self.state["resurfaced_at"] = now
            self.state.setdefault("resurfaced", {})[stale[0]["id"]] = now
            self.notify("mind-stale-" + stale[0]["id"], "An old idea of yours, sir: {}. Still want it, or should I "
                        "let it go?".format(stale[0]["title"]))
        for key, text in tell:
            self.notify(key, text)
        self._retry_pending(now)
        if deep:
            did["review"] = self._review(now)
        self._embed_new()
        with self.lock:
            self._dashboard(now, did)
            self.state["last_pass"] = now
            self.save_state()
        return did

    def _consolidate(self, now, everything=False):
        """Journal days -> facts / ideas / todos (local model). Today's journal waits for the deep pass."""
        if not self.think:
            return 0
        today = datetime.fromtimestamp(now).strftime("%Y-%m-%d")
        n_done = 0
        for j in self.live("journal"):
            if j.get("consolidated") or j.get("host") != self.host or (today in j["id"] and not everything):
                continue
            system = ("You read one day of conversation between Ziad and his assistant Hikari and pull out what "
                      "is worth keeping long-term. Answer ONLY JSON: {\"facts\": [...], \"ideas\": [...], "
                      "\"todos\": [...]}. facts = lasting facts about Ziad (third person). ideas = ideas or plans "
                      "he talked about. todos = things he said he must do. Short strings. Empty lists if nothing.")
            text = self.think(system, j.get("body", "")[-4000:]) or ""
            got = _json_obj(text)
            if not got:
                continue  # no model / no usable answer: try again next pass, never lose the day
            for kind, key in (("fact", "facts"), ("idea", "ideas"), ("task", "todos")):
                for item in (got.get(key) or [])[:5]:
                    item = str(item).strip()
                    if len(item.split()) >= 3:
                        note = self.add(kind, item, source="thinker", links=[j["id"]])
                        if note and kind == "fact":
                            self.log("[mind] learned: " + item)
            self.update(j["id"], consolidated=True)
            n_done += 1
        return n_done

    def _changed(self, since):
        return [n for n in self.live() if float(n.get("stamp") or 0) > since and n["kind"] != "journal"]

    def _merge_duplicates(self, since):
        """Only on the primary device (two devices merging at once could each drop a different copy)."""
        merged = 0
        if not self.primary():
            return 0
        for n in self._changed(since):
            if n.get("status") == "deleted" or n["kind"] in ("problem",):
                continue
            mine = self._words.get(n["id"], set())
            for other in self.live(n["kind"]):
                if other["id"] == n["id"] or other.get("status") == "deleted":
                    continue
                if overlap(mine, self._words.get(other["id"], set())) >= DUP:
                    keep, drop = sorted((n, other), key=lambda x: (x.get("created", ""), x["id"]))
                    if drop.get("body") and drop["body"] not in (keep.get("body") or ""):
                        keep["body"] = ((keep.get("body") or "") + "\n\n" + drop["body"]).strip()
                    keep["links"] = sorted(set(keep.get("links") or []) | set(drop.get("links") or []) - {keep["id"]})
                    self._save(self._touch(keep))
                    self.forget(drop["id"])
                    merged += 1
                    break
        return merged

    def _link(self, since):
        """Each changed note gets links to its closest notes (both ways), like A-MEM."""
        linked = 0
        pool = [n for n in self.live() if n["kind"] != "journal"]
        for n in self._changed(since):
            mine = self._words.get(n["id"], set())
            best = sorted(((overlap(mine, self._words.get(o["id"], set())), o["id"]) for o in pool
                           if o["id"] != n["id"]), reverse=True)[:3]
            for s, oid in best:
                if s < LINK_MIN or oid in (n.get("links") or []):
                    continue
                n["links"] = (n.get("links") or []) + [oid]
                other = self.notes[oid]
                if n["id"] not in (other.get("links") or []):
                    other["links"] = (other.get("links") or []) + [n["id"]]
                    self._save(self._touch(other))
                linked += 1
            self._save(n)
        return linked

    def _resurface(self, now):
        """Ideas nobody has touched or recalled for two weeks: bring one back (once per two weeks each)."""
        if not self.primary():
            return []
        seen, back = self.state.setdefault("seen", {}), self.state.setdefault("resurfaced", {})
        stale = [n for n in self.live("idea")
                 if now - max(float(n.get("stamp") or 0), seen.get(n["id"], 0)) > STALE_DAYS * 86400
                 and now - back.get(n["id"], 0) > STALE_DAYS * 86400]
        stale.sort(key=lambda n: float(n.get("stamp") or 0))
        return stale

    def _problems_found(self, now):
        """Things going wrong: overdue / failed tasks, plus whatever the host's checks report."""
        found = []
        for n in (self.live("task") if self.primary() else ()):
            if n.get("status") == "failed":
                found.append("background task failed: " + n["title"])
            due = _parse_iso(n.get("due"))
            if due and n.get("status") in OPEN and not n.get("job") and now > due + 3600:
                found.append("overdue: " + n["title"])
        for check in self.checks:
            try:
                found += [str(x) for x in (check() or [])]
            except Exception as e:  # noqa: BLE001
                found.append("a health check crashed: {}".format(type(e).__name__))
        return found

    def _problems(self, now, found):
        """Problem notes for what was found (each told once), and solved ones closed. -> (found, to tell)."""
        keys, tell = set(), []
        for text in found:
            key = hashlib.sha1(text.lower().encode()).hexdigest()[:10]
            keys.add(key)
            nid = "problem-" + key
            if nid not in self.notes or self.notes[nid].get("status") != "todo":
                note = {"id": nid, "kind": "problem", "title": text[:120], "status": "todo", "created": _iso(now),
                        "host": self.host, "body": "", "links": []}
                self._save(self._touch(note, now))
                tell.append(("mind-problem-" + key, "Heads up, sir: " + text + "."))
        for p in self.live("problem"):  # gone away: solved
            if p.get("status") == "todo" and p.get("host") == self.host and p["id"][8:] not in keys:
                self.update(p["id"], status="done")
        return found, tell

    def _review(self, now):
        """The local model reads a short status and writes a daily review note (advice, never action)."""
        if not self.think:
            return False
        status = self.status_text(now)
        text = (self.think("You are Hikari's nightly self-check. Read the status of his memory and background "
                           "work. In 3-6 short lines: is anything going wrong, stuck or forgotten, and what should "
                           "he or Hikari look at tomorrow? Plain text.", status) or "").strip()
        if not text:
            return False
        day = datetime.fromtimestamp(now).strftime("%Y-%m-%d")
        self.add("insight", "Nightly review {} ({})".format(day, self.host), text[:1500], source="thinker")
        return True

    def _purge(self, now):
        for n in list(self.notes.values()):
            if n.get("status") == "deleted" and now - float(n.get("stamp") or 0) > TOMBSTONE_DAYS * 86400:
                try:
                    os.remove(self.paths[n["id"]])
                except OSError:
                    pass
                self.notes.pop(n["id"], None)
                self.paths.pop(n["id"], None)
                self._words.pop(n["id"], None)
                self.vectors.pop(n["id"], None)

    def _embed_new(self, limit=40):
        if not self.embed:
            return
        done = 0
        for n in self.live():
            if n["kind"] == "journal":
                continue
            have = self.vectors.get(n["id"])
            if have and have[0] >= float(n.get("stamp") or 0):
                continue
            v = self._vector_of(n["title"] + "\n" + (n.get("body") or "")[:1500])
            if not v:
                return
            self.vectors[n["id"]] = [float(n.get("stamp") or 0), [round(x, 5) for x in v]]
            done += 1
            if done >= limit:
                break
        if done:
            self._write_json("vectors.json", self.vectors)

    def status_text(self, now=None):
        now = self.clock() if now is None else now
        tasks = [n for n in self.live("task") if n.get("status") in OPEN + ("failed",)]
        lines = ["Notes: " + ", ".join("{} {}".format(len(self.live(k)), KINDS[k].lower()) for k in KINDS)]
        lines += ["Open task: {} [{}{}]".format(n["title"], n.get("status"), ", " + n["job"] if n.get("job") else "")
                  for n in tasks[:15]]
        lines += ["Problem: " + p["title"] for p in self.live("problem") if p.get("status") == "todo"]
        lines += ["Recent insight: " + n["title"] for n in sorted(
            self.live("insight"), key=lambda n: -float(n.get("stamp") or 0))[:3]]
        return "\n".join(lines)

    def _dashboard(self, now, did):
        tasks = [n for n in self.live("task") if n.get("status") in OPEN + ("failed",)]
        out = ["# Today in Hikari's mind", "", "_Written by the background thinker at {}._".format(_iso(now)), "",
               "## Problems"] + (["- " + p["title"] for p in self.live("problem") if p.get("status") == "todo"]
                                 or ["- none"])
        out += ["", "## Working on in the background"] + (
            ["- [[{}]] ({}, pass {}/{})".format(n["id"], n["job"], n.get("runs") or 0, n.get("passes") or "-")
             for n in tasks if n.get("job")] or ["- nothing"])
        out += ["", "## His todos"] + (["- [[{}]]{}".format(n["id"], " (due {})".format(n["due"]) if n.get("due") else "")
                                        for n in tasks if not n.get("job")] or ["- none"])
        out += ["", "## Ideas gone quiet"] + (["- " + t for t in did.get("stale", [])[:10]] or ["- none"])
        os.makedirs(self.root, exist_ok=True)
        with open(os.path.join(self.root, "Today.md"), "w", encoding="utf-8") as f:
            f.write("\n".join(out) + "\n")

    def loop(self, sleep=time.sleep, sync=None):
        """Forever: tasks every minute, a light pass every 30 min, a deep pass once a night, sync if given."""
        last_light = last_sync = 0.0
        while True:
            try:
                now = self.clock()
                self.tick(now)
                if sync and now - last_sync > 600:
                    last_sync = now
                    sync()
                deep_day = datetime.fromtimestamp(now).strftime("%Y-%m-%d")
                if datetime.fromtimestamp(now).hour == DEEP_HOUR and self.state.get("deep_day") != deep_day:
                    self.state["deep_day"] = deep_day
                    self.log("[mind] deep pass: {}".format(_short(self.sleep_pass(deep=True, now=now))))
                    last_light = now
                elif now - last_light > THINK_EVERY:
                    last_light = now
                    did = self.sleep_pass(now=now)
                    if did["consolidated"] or did["merged"] or did["problems"]:
                        self.log("[mind] pass: {}".format(_short(did)))
            except Exception as e:  # noqa: BLE001  (the thinker must never take Hikari down)
                self.log("[mind] {}: {}".format(type(e).__name__, e))
            sleep(TICK)

    # ---------- sync ----------
    def changes_since(self, stamp, limit=150):
        with self.lock:
            out = [dict(n) for n in self.notes.values() if float(n.get("stamp") or 0) > float(stamp or 0)]
        out.sort(key=lambda n: float(n.get("stamp") or 0))
        return out[:limit]

    def merge(self, notes):
        """Notes from the other device; the newer stamp wins. Returns how many changed here."""
        changed = 0
        with self.lock:
            for n in notes or ():
                if not isinstance(n, dict) or not n.get("id") or n.get("kind") not in KINDS:
                    continue
                if not re.match(r"^[a-z0-9-]+$", str(n["id"])):
                    continue  # never a path
                try:
                    theirs = float(n.get("stamp") or 0)
                except (TypeError, ValueError):
                    continue
                mine = self.notes.get(n["id"])
                if mine and float(mine.get("stamp") or 0) >= theirs:
                    continue
                n = {k: v for k, v in n.items() if k in FIELDS or k == "body"}
                n["links"] = [x for x in (n.get("links") or []) if isinstance(x, str)]
                self._save(n)
                changed += 1
        return changed

    def sync(self, post):
        """One round with the other device. post(payload) -> {"notes": [...], "now": stamp} or None."""
        sent_at = self.clock()
        mine = self.changes_since(self.state.get("sent_until", 0))
        if len(mine) >= 150:  # more next round, from where this batch stops
            sent_at = float(mine[-1].get("stamp") or sent_at)
        reply = post({"since": self.state.get("peer_since", 0), "notes": mine})
        if not isinstance(reply, dict):
            return None
        got = self.merge(reply.get("notes"))
        self.state["sent_until"] = sent_at
        if reply.get("now"):
            self.state["peer_since"] = reply["now"]
        self.save_state()
        return got

    def serve_sync(self, payload):
        """The other side of sync(): merge theirs, send ours."""
        payload = payload if isinstance(payload, dict) else {}
        now = self.clock()
        theirs = payload.get("notes") or []
        ours = self.changes_since(payload.get("since") or 0)
        sent = {n["id"] for n in theirs if isinstance(n, dict)}
        self.merge(theirs)
        if len(ours) >= 150:
            now = float(ours[-1].get("stamp") or now)
        return {"notes": [n for n in ours if n["id"] not in sent], "now": now}

    # ---------- talking about it ----------
    def answer(self, text):
        """His spoken / typed commands about the mind. The reply, or None if it isn't one."""
        t = re.sub(r"\s+", " ", (text or "").strip())
        low = t.lower().rstrip(".!?")
        m = re.match(r"^(?:hikari,? |nour,? )?(?:remember (?:this |an |my )?idea|(?:new |save (?:an |this |my )?)?idea|"
                     r"i (?:have|had|got) an idea)[:,]?\s+(?:that |about |to )?(.{4,})$", t, re.I)
        if m:
            self.add("idea", m.group(1).rstrip("."), source="said")
            return "Saved that idea, sir. I'll link it up and bring it back if it goes quiet."
        m = re.match(r"^(?:think about|mull over|work on|research) (.{4,}?)(?: (?:in the background|for a while|"
                     r"over the next (?:few|\d+) days|when you(?:'re| are) free))+$", t, re.I)
        if m:
            topic = m.group(1).rstrip(".")
            if risky(topic):
                return "That touches money, deleting or passwords, sir, so I won't work on it on my own."
            self.add_task(topic, job="think")
            return "On it, sir. I'll think about {} every few hours and tell you when I'm done.".format(topic)
        m = re.match(r"^(?:watch|keep an eye on) (https?://\S+)(?: for changes)?$", t, re.I)
        if m:
            self.add_task("watch " + m.group(1), job="watch", url=m.group(1))
            return "Watching it, sir. I'll tell you when that page changes."
        m = re.match(r"^(?:add|put) (?:a )?(?:task|todo|to-do)[:,]?\s+(.{4,})$|^add (.{4,}?) to my (?:tasks|todos|to-?do list)$",
                     t, re.I)
        if m:
            title = (m.group(1) or m.group(2)).rstrip(".")
            self.add_task(title, due=due_in(title, self.clock()))
            return "Added to your tasks, sir."
        m = re.match(r"^(?:i'?m done with|i finished|mark) (?:the )?(?:task )?(.{3,}?)(?: (?:as )?done)?$", low)
        if m and (low.startswith("mark") and low.endswith("done") or not low.startswith("mark")):
            hits = self.search(m.group(1), k=1, kinds=("task",))
            if hits and hits[0].get("status") in OPEN:
                self.update(hits[0]["id"], status="done")
                return "Marked done, sir: {}.".format(hits[0]["title"])
            return None
        if re.search(r"\bwhat(?:'s| is| are) (?:on )?your mind\b|\bwhat are you (?:thinking about|working on)"
                     r"(?: in the background)?\b", low):
            running = [n["title"] for n in self.live("task") if n.get("job") and n.get("status") in OPEN]
            ins = sorted(self.live("insight"), key=lambda n: -float(n.get("stamp") or 0))[:1]
            said = "I'm thinking about {}.".format(_join(running[:4])) if running else "Nothing in the background."
            if ins:
                said += " Latest thought: {}.".format(ins[0]["title"])
            return said + " Sir."
        m = re.search(r"\bwhat (?:ideas|notes) (?:do i have|have i saved|did i save)(?: about (.+))?", low)
        if m:
            hits = self.search(m.group(1), k=5, kinds=("idea",)) if m.group(1) else sorted(
                self.live("idea"), key=lambda n: -float(n.get("stamp") or 0))[:5]
            return ("Your ideas{}: {}.".format(" about " + m.group(1) if m.group(1) else "",
                                               _join([n["title"] for n in hits]))) if hits else \
                "I don't have any ideas saved{}, sir.".format(" about that" if m.group(1) else "")
        if re.search(r"\b(?:my|what are my) (?:tasks|todos|to-?dos|to-?do list)\b|\bwhat'?s on my (?:list|to-?do)\b", low):
            todo = [n["title"] for n in self.live("task") if not n.get("job") and n.get("status") in OPEN]
            return "Your tasks: {}.".format(_join(todo[:8])) if todo else "Your task list is empty, sir."
        if re.search(r"^(?:hey )?(?:is )?everything (?:ok|okay|alright|all right|good|fine|going (?:ok|well|fine))"
                     r"(?: with you| at home| sir)?$|^(?:is )?anything (?:wrong|broken)(?: with you)?$|"
                     r"\bhow(?:'s| is) your (?:brain|mind|memory)\b", low):
            probs = [p["title"] for p in self.live("problem") if p.get("status") == "todo"]
            count = sum(1 for n in self.live() if n["kind"] != "journal")
            head = "I'm keeping {} notes.".format(count)
            return head + (" Problems I've spotted: {}.".format(_join(probs[:5])) if probs else
                           " Nothing's wrong that I can see, sir.")
        return None


def _mtime(path):
    try:
        return os.path.getmtime(path)
    except OSError:
        return 0


def risky(*texts):
    for t in texts:
        m = HARD_NO.search(t or "")
        if m:
            return m.group(0)
    return None


def _join(items):
    items = [str(i) for i in items if i]
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1] if items else ""


def _short(did):
    return ", ".join("{} {}".format(k, len(v) if isinstance(v, list) else v) for k, v in did.items())


def _parse_iso(v):
    try:
        return datetime.strptime(str(v), "%Y-%m-%d %H:%M").timestamp() if v else None
    except ValueError:
        return None


def _json_obj(text):
    m = re.search(r"\{.*\}", text or "", re.S)
    try:
        got = json.loads(m.group(0)) if m else {}
        return got if isinstance(got, dict) else {}
    except ValueError:
        return {}


def _cos(a, b):
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na, nb = math.sqrt(sum(x * x for x in a)), math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


def _fetch(url):
    """Page text for `watch` (GET only, capped, tags and scripts stripped)."""
    try:
        import requests
        r = requests.get(url, timeout=20, headers={"User-Agent": "Hikari-watch/1.0"}, stream=True)
        r.raise_for_status()
        raw = r.raw.read(WATCH_BYTES, decode_content=True).decode(r.encoding or "utf-8", "ignore")
    except ImportError:
        from urllib.request import Request, urlopen
        with urlopen(Request(url, headers={"User-Agent": "Hikari-watch/1.0"}), timeout=20) as r:
            raw = r.read(WATCH_BYTES).decode("utf-8", "ignore")
    raw = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", raw)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", raw)).strip()


def due_in(text, now=None):
    """'in 3 days' / 'tomorrow' -> epoch, or None (small helper for todos with a due time)."""
    now = time.time() if now is None else now
    m = re.search(r"\bin (\d+) (minute|hour|day|week)s?\b", text or "", re.I)
    if m:
        return now + int(m.group(1)) * {"minute": 60, "hour": 3600, "day": 86400, "week": 604800}[m.group(2).lower()]
    if re.search(r"\btomorrow\b", text or "", re.I):
        return (datetime.fromtimestamp(now) + timedelta(days=1)).replace(hour=9, minute=0, second=0).timestamp()
    return None
