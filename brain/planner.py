"""Several jobs in one breath ("turn off the lights, set a 10 minute timer and then play lofi"):
free models often did the first and stopped. Here the request is split into its parts before the model
sees it, the model is told to do every part in order, and the turn gets extra tool rounds.
Pure text rules: no model call."""
import re

_VERBS = (r"open|close|play|pause|resume|stop|skip|set|add|remind|text|message|send|email|turn|switch|start|"
          r"make|search|look|find|check|tell|show|put|create|move|mute|unmute|call|lock|read|write|save|"
          r"schedule|cancel|delete|remove|book|draw|summari[sz]e|translate|order|copy|paste|clear|dim|raise|"
          r"lower|snap|minimi[sz]e|maximi[sz]e|go|take|note|research|watch|quiz|give|get|ask")
_SPLIT = re.compile(r"\s*(?:,\s*(?:and\s+)?(?:then\s+)?|;\s*|\s+and\s+then\s+|\s+then\s+|\s+after that,?\s+|"
                    r"\s+and\s+also\s+|\s+also\s+|\s+and\s+|\.\s+(?:then\s+|also\s+|and\s+)?)"
                    r"(?=(?:please\s+|can you\s+|could you\s+)?(?:" + _VERBS + r")\b)", re.I)
EXTRA_ROUNDS = 3
# Wave 4: "remind me to call mom and tell her I'm late", "text Sam and ask if he's coming": the part after
# "and" is what the reminder or message says, not a second job. Only a device command ends it.
_CARRIES = re.compile(r"^(?:please\s+|can you\s+|could you\s+)?(?:remind|text|message|send|email|write|note|tell|ask|"
                      r"add\b.{0,40}\b(?:to-?do|list|note)|schedule|book)\b", re.I)
_DEVICE = re.compile(r"^(?:please\s+|can you\s+|could you\s+)?(?:open|close|play|pause|resume|stop|skip|set|turn|switch|"
                     r"start|mute|unmute|lock|dim|raise|lower|snap|minimi[sz]e|maximi[sz]e|search|look|show|clear|"
                     r"draw|take)\b", re.I)
# A title, not two jobs: "play Stop and Stare", "play Search and Destroy".
_TITLE = re.compile(r"^(?:play|put on|queue)\b", re.I)


def steps(text: str) -> list:
    """The separate jobs in a request, or [] when it's just one."""
    t = (text or "").strip()
    if len(t) > 400:
        return []
    parts = [p.strip(" ,.;") for p in _SPLIT.split(t)]
    merged = []
    for p in parts:
        if merged and (len(p.split()) < 2 or (_CARRIES.match(merged[-1]) and not _DEVICE.match(p))
                       or (_TITLE.match(merged[-1]) and len(p.split()) <= 2 and not _DEVICE.match(p)
                           and " and " in t)):
            merged[-1] = f"{merged[-1]} and {p}" if p else merged[-1]   # part of the job before it
        elif p:
            merged.append(p)
    merged = [p for p in merged if len(p.split()) >= 2]
    return merged if 2 <= len(merged) <= 6 else []


def note(parts) -> str:
    listed = " ".join(f"{i}) {p}." for i, p in enumerate(parts, 1))
    return (f"[He asked for {len(parts)} things: {listed} Do every one, in this order, calling a tool for each "
            "that needs one; don't stop after the first and don't ask which he meant. If one fails, still do "
            "the rest and say which failed. Then confirm them together in one short sentence.]\n")
