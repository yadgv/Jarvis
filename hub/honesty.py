"""Honest replies from the hub's free brain.

The hub's chat brain has no tools: it can't shut the PC down, pause a video, add a calendar event or send an
email. Weak free models still say "Shutting down now, sir" (log, Dec 11-13). `fix()` swaps any sentence that
claims an action was done (or is happening right now) for one plain honest line, so Hikari never says he did
something he didn't. Python 3.8, stdlib only.
"""
import re

HONEST = "I can't do that from here right now, sir."

_VERBS = (r"(?:shut(?:ting)?(?: \w+)? down|turn(?:ing|ed)?(?: \w+){0,2} (?:on|off|up|down)|"
          r"paus(?:e|ing|ed)|play(?:ing|ed)?|skip(?:ping|ped)?|mut(?:e|ing|ed)|restart(?:ing|ed)?|"
          r"reboot(?:ing|ed)?|clos(?:e|ing|ed)|open(?:ing|ed)?|launch(?:ing|ed)?|start(?:ing|ed)?|"
          r"stop(?:ping|ped)?|send(?:ing)?|sent|email(?:ing|ed)?|add(?:ing|ed)?|schedul(?:e|ing|ed)|"
          r"book(?:ing|ed)?|set(?:ting)?|sav(?:e|ing|ed)|delet(?:e|ing|ed)|remov(?:e|ing|ed)|mov(?:e|ing|ed)|"
          r"creat(?:e|ing|ed)|download(?:ing|ed)?|install(?:ing|ed)?|lock(?:ing|ed)?|dim(?:ming|med)?|"
          r"switch(?:ing|ed)?|order(?:ing|ed)?|buy(?:ing)?|bought)")

# "I've added it", "I just sent the email", "Shutting down now", "Pausing the video now",
# "Done, it's on your calendar", "I'll turn it off now".
_CLAIM = re.compile(
    r"^(?:okay,?\s+|ok,?\s+|alright,?\s+|sure,?\s+|right,?\s+|done[,.!]?\s*)?(?:sir,?\s+)?(?:"
    r"(?:I['’]ve|I have|I['’]m|I am|I)\s+(?:just\s+|now\s+|already\s+|gone ahead and\s+)?" + _VERBS + r"\b(?! to\b)|"
    r"(?:I['’]ll|I will|let me)\s+(?:\w+\s+){0,1}?" + _VERBS + r"\b[^?]{0,60}\b(?:now|right away|immediately)\b|"
    + _VERBS + r"\b[^?]{0,60}\b(?:now|right away|immediately)\b|"
    r"(?:it['’]s|it is)\s+(?:done|on your calendar|in your calendar|scheduled|sent|booked)\b|"
    r"all (?:done|set)\b)", re.I)


def _sentences(text):
    return [s for s in re.split(r"(?<=[.!?])\s+", (text or "").strip()) if s]


def claims_action(sentence):
    """True if the sentence says an action was (or is being) done. Questions never count."""
    s = (sentence or "").strip()
    return bool(s) and not s.endswith("?") and bool(_CLAIM.search(s))


def fix(reply):
    """The reply with action claims swapped for one honest line (said once). Returns (text, changed)."""
    out, changed = [], False
    for s in _sentences(reply):
        if claims_action(s):
            changed = True
            if HONEST not in out:
                out.append(HONEST)
        else:
            out.append(s)
    return " ".join(out), changed
