"""Rank emails for speaking: important ones first and in detail, routine ones in one line, noise only counted.

ziad (Dec 7): "when he reads out my emails he goes on for way too long and doesn't go in depth about the
important ones". No model call: headers + a few words decide. Shared by PC Hikari (skills/email_reader.py)
and the room hub (hub/nano_hub.py), so it stays Python 3.8 + stdlib only.
"""
import re

IMPORTANT, ROUTINE, NOISE = 2, 1, 0

NOREPLY = re.compile(r"no-?reply|do-?not-?reply|notifications?@|newsletter|news@|mailer|marketing|promo|"
                     r"info@|hello@|team@|updates?@|digest|bounce", re.I)
NOISE_WORDS = re.compile(r"\b(?:sale|% off|deal|discount|promo|offer ends|unsubscribe|newsletter|webinar|"
                         r"new arrivals|limited time|free shipping|recommended for you|weekly digest|"
                         r"don'?t miss|last chance|sponsored)\b", re.I)
URGENT = re.compile(r"\b(?:urgent|asap|deadline|due|overdue|today|tomorrow|final notice|action required|"
                    r"security (?:alert|code)|verification code|sign-?in|password|suspicious|invoice|payment|"
                    r"refund|bill|charge|interview|offer letter|accepted|rejected|grade|marks?|exam|midterm|"
                    r"assignment|quiz|canvas|professor|prof\.?|teacher|school|appointment|doctor|bank)\b", re.I)


def score(sender, subject, snippet="", headers=None):
    """IMPORTANT, ROUTINE or NOISE. headers: a dict-like of the email's headers (optional)."""
    h = headers or {}
    get = (lambda k: h.get(k) or "") if hasattr(h, "get") else (lambda k: "")
    text = "{} {}".format(subject or "", snippet or "")
    bulk = bool(get("List-Unsubscribe") or get("List-Id")) or \
        str(get("Precedence")).lower() in ("bulk", "list", "junk")
    robot = bool(NOREPLY.search(sender or ""))
    urgent = bool(URGENT.search(subject or "")) or bool(URGENT.search(snippet or "")) and not bulk
    person = not bulk and not robot
    if urgent and not NOISE_WORDS.search(subject or ""):
        return IMPORTANT
    if person and re.match(r"\s*(?:re|fwd?):", subject or "", re.I):
        return IMPORTANT  # a conversation he's in
    if person:
        return IMPORTANT if "?" in text else ROUTINE
    if bulk and NOISE_WORDS.search(text) or bulk and robot:
        return NOISE
    return ROUTINE


def rank(items):
    """items: [{"sender", "subject", "snippet", "headers"?, ...}] newest first. Adds "level"; returns them
    important first, then routine, then noise (newest first within each)."""
    for it in items:
        who = "{} {}".format(it.get("sender") or "", it.get("addr") or "")
        it["level"] = score(who, it.get("subject"), it.get("snippet", ""), it.get("headers"))
    return sorted(items, key=lambda it: -it["level"])  # sorted() is stable: newest first stays


HOW_TO_SAY = ("How to say it: be short. Start with how many new emails. Give each IMPORTANT one two sentences "
              "(who, what they want, any date or amount). Give each ROUTINE one a few words in one sentence "
              "together. Don't read NOISE: just say how many promos/newsletters there were. Then offer to read "
              "any of them in full. Never read addresses aloud.")


def spoken_listing(items, detail=400, short=80):
    """Lines for the model: important ones with a long snippet, routine with a short one, noise only counted."""
    ranked = rank(items)
    out = []
    for it in ranked:
        if it["level"] == NOISE:
            continue
        tag = "IMPORTANT" if it["level"] == IMPORTANT else "ROUTINE"
        snip = (it.get("snippet") or "")[:detail if it["level"] == IMPORTANT else short]
        when = (it.get("when") + " ") if it.get("when") else ""
        out.append("- [{}] {}from {}: {}{}".format(tag, when, it.get("sender") or "?", it.get("subject") or
                                                    "(no subject)", " — " + snip if snip else ""))
    noise = [it for it in ranked if it["level"] == NOISE]
    if noise:
        out.append("- [NOISE] {} promo/newsletter email{} (from {})".format(
            len(noise), "" if len(noise) == 1 else "s", ", ".join(sorted({it.get("sender") or "?"
                                                                           for it in noise})[:4])))
    return out
