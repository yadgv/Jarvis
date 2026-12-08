"""Bills, deadlines and packages, picked out of his new emails (ziad, Dec 8).

The hub's email watcher (hub_tasks.EmailWatcher) hands every new email (sender, subject, first lines) here.
Plain patterns pick out:
  bill      "bill / statement / amount due / payment due / invoice" + an amount and/or a due date
  deadline  "due / deadline / expires / renew by / last day / submit by" + a date
  package   "shipped / on its way / out for delivery / delivered" (+ "arriving <day>")
and keeps them in ~/.jarvis-hub/mail_watch.json. Then (through proactive.Nudger):
  - bills and deadlines: the evening before (from 6 PM) and that morning (from 9 AM);
  - packages: "out for delivery" and "delivered" as soon as the email comes; delivered ones go after 3 days.
"What bills do I have", "what's due", "where are my packages", "I paid the Rogers bill".

No model: email text is data, read only by these patterns, never followed. Python 3.8, stdlib only."""
import json
import os
import re
import threading
import time
from datetime import date, datetime, timedelta

MONTHS = {m: i + 1 for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}
_MON = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"
DATE_PATTERNS = [
    re.compile(r"\b" + _MON + r"\s+(\d{1,2})(?:st|nd|rd|th)?(?:,?\s+(20\d\d))?\b", re.I),   # Dec 15, 2026
    re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+" + _MON + r"(?:,?\s+(20\d\d))?\b", re.I),   # 15 Dec 2026
    re.compile(r"\b(20\d\d)-(\d\d)-(\d\d)\b"),                                               # 2026-12-15
    re.compile(r"\b(\d{1,2})/(\d{1,2})/(20\d\d|\d\d)\b"),                                    # 12/15/2026
]
AMOUNT = re.compile(r"(?:\$|CAD\s?|USD\s?)\s?(\d{1,3}(?:,\d{3})*(?:\.\d{2})?|\d+(?:\.\d{2})?)", re.I)
PROMO = re.compile(r"\b(sale|% off|deal|coupon|promo|free (?:shipping|delivery)|shop now|newsletter|"
                   r"unsubscribe from|webinar|sweepstakes)\b", re.I)
BILL = re.compile(r"\b(bill|statement (?:is )?(?:ready|available)|amount due|payment due|minimum payment|"
                  r"invoice|balance due|autopay|pre-?authori[sz]ed payment)\b", re.I)
DEADLINE = re.compile(r"\b(due (?:on|by|date)|deadline|expires?|expiring|renew (?:by|before)|last day|"
                      r"submit (?:by|before)|respond by|must be (?:received|completed) by)\b", re.I)
PKG = [("delivered", re.compile(r"\b(has been delivered|was delivered|delivered today|package delivered|"
                                r"your (?:order|package|parcel) (?:was |has been )?delivered)\b", re.I)),
       ("out", re.compile(r"\bout for delivery\b", re.I)),
       ("shipped", re.compile(r"\b(has shipped|have shipped|shipped|on (?:its|the) way|in transit|"
                              r"arriving (?:today|tomorrow|on|by|mon|tue|wed|thu|fri|sat|sun)|"
                              r"shipment|tracking number)\b", re.I))]
ARRIVING = re.compile(r"\barriving\s+(today|tomorrow|monday|tuesday|wednesday|thursday|friday|saturday|sunday)",
                      re.I)
STATUS_WORD = {"shipped": "on its way", "out": "out for delivery today", "delivered": "delivered"}

BILLS_ASK = re.compile(r"\b(?:what|any|which) (?:bills?|payments?)\b|\bbills? (?:do i have|due|coming)\b|"
                       r"\bwhat(?:'s| is) due\b|\bany deadlines\b|\bwhat do i (?:owe|have to pay)\b")
PKG_ASK = re.compile(r"\b(?:where(?:'s| is| are)|any|track) (?:my )?(?:packages?|parcels?|deliver(?:y|ies)|orders?)\b|"
                     r"\b(?:packages?|deliver(?:y|ies)) (?:coming|today|status)\b")
PAID = re.compile(r"\bi (?:paid|did|submitted|renewed|got|picked up|grabbed) (?:the |my )?(.{2,40}?)"
                  r"(?: bill| one| package| parcel| order)?$")


def parse_date(text, today):
    """The first date in text (a date), assuming the next one coming when no year is given."""
    low = text.lower()
    if re.search(r"\bdue today\b", low):
        return today
    if re.search(r"\bdue tomorrow\b", low):
        return today + timedelta(days=1)
    for i, pat in enumerate(DATE_PATTERNS):
        m = pat.search(text)
        if not m:
            continue
        g = m.groups()
        try:
            if i == 0:
                d = date(int(g[2]) if g[2] else today.year, MONTHS[g[0][:3].lower()], int(g[1]))
            elif i == 1:
                d = date(int(g[2]) if g[2] else today.year, MONTHS[g[1][:3].lower()], int(g[0]))
            elif i == 2:
                return date(int(g[0]), int(g[1]), int(g[2]))
            else:
                y = int(g[2]) + (2000 if len(g[2]) == 2 else 0)
                return date(y, int(g[0]), int(g[1]))
        except (ValueError, KeyError):
            continue
        if not (g[2] if i < 2 else True) and d < today - timedelta(days=60):
            d = d.replace(year=d.year + 1)
        return d
    return None


def _short(sender):
    s = re.sub(r"\b(no-?reply|noreply|notifications?|alerts?|team|support|billing|customer service)\b", "",
               sender or "", flags=re.I)
    s = re.sub(r"[\"'<>]|@.*$", "", s).strip(" .-,|")
    return s or (sender or "someone")


def extract(sender, subject, snippet, today=None):
    """One email -> a watch item dict, or None."""
    today = today or date.today()
    text = "{} | {}".format(subject or "", snippet or "")
    if PROMO.search(subject or ""):
        return None
    who = _short(sender)
    for status, pat in PKG:
        if pat.search(text) and not BILL.search(subject or ""):
            item = {"kind": "package", "from": who, "status": status, "title": (subject or "")[:80]}
            m = ARRIVING.search(text)
            if m:
                item["arriving"] = m.group(1).lower()
            return item
    due = parse_date(text, today)
    if BILL.search(text):
        m = AMOUNT.search(text)
        if m or due:
            item = {"kind": "bill", "from": who, "title": (subject or "")[:80]}
            if m:
                item["amount"] = m.group(1)
            if due:
                item["due"] = due.isoformat()
            return item
    if DEADLINE.search(text) and due and due >= today:
        return {"kind": "deadline", "from": who, "title": (subject or "")[:80], "due": due.isoformat()}
    return None


def _when(d, today):
    if d == today:
        return "today"
    if d == today + timedelta(days=1):
        return "tomorrow"
    if 0 < (d - today).days < 7:
        return d.strftime("%A")
    return d.strftime("%b %d").replace(" 0", " ")


def _cap(s):
    return s[:1].upper() + s[1:]


def describe(item, today):
    if item["kind"] == "package":
        s = "your package from {} is {}".format(item["from"], STATUS_WORD.get(item["status"], item["status"]))
        if item["status"] == "shipped" and item.get("arriving"):
            s += ", arriving " + item["arriving"]
        return s
    what = "the {} bill".format(item["from"]) if item["kind"] == "bill" else "{} ({})".format(
        item["title"] or "something", item["from"])
    if item.get("amount"):
        what += " for ${}".format(item["amount"])
    if item.get("due"):
        what += ", due " + _when(date.fromisoformat(item["due"]), today)
    return what


class MailWatch:
    def __init__(self, folder, activity=None):
        self.path = os.path.join(folder, "mail_watch.json")
        self.activity = activity
        self.lock = threading.Lock()
        try:
            with open(self.path) as f:
                self.items = json.load(f)
        except (OSError, ValueError):
            self.items = []

    def _save(self):
        try:
            with open(self.path, "w") as f:
                json.dump(self.items[-100:], f)
        except OSError:
            pass

    def on_mails(self, mails, now=None):
        """New emails [(uid, sender, subject, snippet)] from the email watcher. How many items it kept."""
        now = time.time() if now is None else now
        today = datetime.fromtimestamp(now).date()
        kept = 0
        with self.lock:
            for _, sender, subject, snippet in mails:
                item = extract(sender, subject, snippet, today)
                if not item:
                    continue
                item["t"] = now
                same = [i for i in self.items if i["kind"] == item["kind"] and i["from"] == item["from"]
                        and (item["kind"] == "package" or i.get("due") == item.get("due"))]
                for old in same:  # a newer email about the same package / bill replaces the old one
                    self.items.remove(old)
                    if item["kind"] == "package" and old.get("told") and old["status"] == item["status"]:
                        item["told"] = old["told"]
                self.items.append(item)
                kept += 1
                if self.activity is not None:
                    self.activity.add("email", "Noted: " + describe(item, today) + ".")
            self._save()
        return kept

    def open_items(self, now=None):
        now = time.time() if now is None else now
        today = datetime.fromtimestamp(now).date()
        out = []
        for i in self.items:
            if i.get("done"):
                continue
            if i["kind"] == "package" and i["status"] == "delivered" and now - i["t"] > 3 * 86400:
                continue
            if i["kind"] == "package" and now - i["t"] > 21 * 86400:
                continue
            if i.get("due") and date.fromisoformat(i["due"]) < today - timedelta(days=1):
                continue
            if i["kind"] != "package" and not i.get("due") and now - i["t"] > 30 * 86400:
                continue
            out.append(i)
        return out

    def tick(self, now, nudger):
        """now: datetime. Says what's due / arriving through nudger."""
        today = now.date()
        stamp = now.timestamp()
        changed = False
        for i in self.open_items(stamp):
            key = "{}:{}:{}".format(i["kind"], i["from"], i.get("due") or i.get("status"))
            if i["kind"] == "package":
                if i["status"] in ("out", "delivered") and not i.get("told") and stamp - i["t"] < 12 * 3600:
                    if nudger.send(key, "Sir, " + describe(i, today) + ".", "an email from {} said so".format(i["from"])):
                        i["told"] = stamp
                        changed = True
                continue
            if not i.get("due"):
                continue
            d = date.fromisoformat(i["due"])
            if (d == today + timedelta(days=1) and now.hour >= 18) or (d == today and now.hour >= 9):
                nudger.send(key + ":" + str(today), "Reminder: " + describe(i, today) + ".",
                            "an email from {} gave that date".format(i["from"]))
        if changed:
            with self.lock:
                self._save()

    def answer(self, text, now=None):
        """His questions about bills / packages, and "I paid the X bill". The reply, or None."""
        now = time.time() if now is None else now
        today = datetime.fromtimestamp(now).date()
        m = PAID.search(text)
        if m:
            words = [w for w in re.findall(r"[a-z0-9]+", m.group(1).lower()) if len(w) > 2]
            hit = [i for i in self.open_items(now)
                   if words and any(w in (i["from"] + " " + i["title"]).lower() for w in words)]
            if hit:
                with self.lock:
                    for i in hit:
                        i["done"] = True
                    self._save()
                return "Got it, I've crossed off " + describe(hit[0], today).split(",")[0] + "."
        if PKG_ASK.search(text):
            pk = [i for i in self.open_items(now) if i["kind"] == "package"]
            if not pk:
                return "No packages I know of, sir. I only see shipping emails that come to your Gmail."
            return _cap("; ".join(describe(i, today) for i in pk[-5:]) + ".")
        if BILLS_ASK.search(text):
            due = sorted((i for i in self.open_items(now) if i["kind"] in ("bill", "deadline")),
                         key=lambda i: i.get("due") or "9999")
            if not due:
                return "Nothing due that I've seen in your email, sir."
            return _cap("; ".join(describe(i, today) for i in due[:5]) + ".")
        return None
