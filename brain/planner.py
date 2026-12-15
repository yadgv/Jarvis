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


def steps(text: str) -> list:
    """The separate jobs in a request, or [] when it's just one."""
    t = (text or "").strip()
    if len(t) > 400:
        return []
    parts = [p.strip(" ,.;") for p in _SPLIT.split(t)]
    parts = [p for p in parts if len(p.split()) >= 2]
    return parts if 2 <= len(parts) <= 6 else []


def note(parts) -> str:
    listed = " ".join(f"{i}) {p}." for i, p in enumerate(parts, 1))
    return (f"[He asked for {len(parts)} things: {listed} Do every one, in this order, calling a tool for each "
            "that needs one; don't stop after the first and don't ask which he meant. If one fails, still do "
            "the rest and say which failed. Then confirm them together in one short sentence.]\n")
