"""Commands Whisper gets wrong, put right before anything acts on them (PC and room hub).

"Wall mode" came out as "Walmart. Walmart.", "game mode on" as "Game Moodle on.", "lights off" as "Light Officer."
(jarvis.log, Dec 2026). fix() only touches a sentence that is nothing but one misheard command, with or without
his name in front, so "what time does Walmart close" is left alone. Add new ones to _COMMANDS.
strip_hint() drops the word hint when Whisper repeats it back. Python 3.8, stdlib only."""
import re

_MODE = r"(?:mode|modes|mod|mood|moat|mold|mowed|moon|moodle|model|modem|motor)"
_COMMANDS = [(re.compile(p), r) for p, r in (
    (r"(?:wall? ?marts?|wal ?mode|(?:wall|walls|wal|war|warm|whole|while|world) " + _MODE + r")", "wall mode"),
    (r"(?:desk|desks|disk|disc|dusk|desc|death) " + _MODE + r"|desk ?mode", "desk mode"),
    (r"(?:game|games|gain|gaming) " + _MODE + r"( on| off)?", r"game mode\1"),
    (r"(?:focus|focused|folks) " + _MODE + r"( on| off)?", r"focus mode\1"),
    (r"(?:light|lights) officer|(?:light|lights|light's) (?:of|soft|loft|cough)|(?:late|life's|like's) off|"
     r"(?:let'?s|late to|light'?s to|lights to) off", "lights off"),
    (r"(?:projectile|project or|protector|projected|projectors) (on|off)", r"projector \1"),
)]
_NAME = re.compile(r"^((?:hey |hi |ok |okay |yo |ya )?(?:hikari|nour|noor|jarvis))[ ,]+", re.I)
_POLITE = re.compile(r"[ ,]+(?:please|sir|hikari|nour|jarvis|thanks|thank you)$")


def _plain(text):
    t = re.sub(r"[^\w\s']", " ", (text or "").lower().replace("\u2019", "'"))
    return re.sub(r"\s+", " ", t).strip()


def fix(text):
    """The command he said when the whole sentence is a known mishearing of one, else text unchanged."""
    name = _NAME.match(text or "")
    t = _POLITE.sub("", _plain(text[name.end():] if name else text))
    words = t.split()
    if not words or len(words) > 8:
        return text
    half = len(words) // 2
    if len(words) % 2 == 0 and words[:half] == words[half:]:   # said twice: "Walmart. Walmart."
        t = " ".join(words[:half])
    for pattern, command in _COMMANDS:
        m = pattern.fullmatch(t)
        if m:
            right = " ".join(m.expand(command).split()) if m.groups() else command
            if right == t:
                return text   # heard right: leave his words alone
            return (name.group(1) + ", " if name else "") + right.capitalize() + "."
    return text


def strip_hint(text, name, vocab):
    """Whisper sometimes "hears" its own word hint in noise ("Ow! Ow! Talking to Hikari, breadboard, Cue, ..."):
    keep only what came before it. vocab: the words the hint held."""
    m = re.search(r"\btalking to (?:jarvis|" + re.escape(name) + r")\b(\s+about\b|,)?", text or "", re.I)
    if not m:
        return text
    tail = text[m.end():].lower()
    if (m.group(1) or "").strip().lower() == "about" or sum(1 for w in vocab if w.lower() in tail) >= 2 \
            or len(re.findall("talking to", text, re.I)) > 1:
        return text[:m.start()].strip()
    return text
