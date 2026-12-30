"""Optional: answer easy questions with a free model running on this PC (Ollama).

Idea from OpenJarvis (github.com/open-jarvis/OpenJarvis, Apache-2.0), which
routes each query to a local or cloud model by how hard it looks. The scoring
below is cut down from its learning/routing/complexity.py for spoken questions.

Easy = short, needs no tool (weather, timers, music, email, the screen...),
and no deep reasoning, e.g. "how many ounces in a pound" or "tell me a joke".
Everything else, and anything the local model isn't sure about, goes to Claude
as before. Off unless LOCAL_MODEL is set in config.py.

Setup (Windows):
  1. Install Ollama from ollama.com/download (it runs in the background), or LM Studio
     with its server on (port 1234).
  2. In a terminal: ollama pull qwen3.5:9b     (about 6.5 GB; fits the RTX 5060's 8 GB)
  3. Nothing else: detect() finds whichever server is running and the model it has
     (config.LOCAL_MODEL first if that one is there). Server off = cloud brains, as before.

detect() also makes it a brain in providers.order() ("local" in BRAIN_ORDER, with tools),
so it answers normal turns when the free cloud ones are rested or slow; LOCAL_FIRST = True
in config.py puts it before them."""
import re
import time

import config

URL = getattr(config, "LOCAL_MODEL_URL", "http://localhost:11434/v1/chat/completions")
# OpenAI-style servers to look for, in order: Ollama, LM Studio (config LOCAL_MODEL_URL first).
SERVERS = list(dict.fromkeys([URL.split("/v1/")[0], "http://localhost:11434", "http://localhost:1234"]))
DETECT_EVERY = 30        # seconds between looks (a server that just started is found within this)
_NOT_CHAT = re.compile(r"embed|nomic|bge|minilm|rerank|whisper|clip|vision-?encoder", re.I)
_found = {"at": -1e9, "target": None}
MAX_WORDS = 18          # longer requests go to Claude
RETRY_MINUTES = 5       # after Ollama fails to answer, leave it alone this long
HANDOFF = "[claude]"

# From OpenJarvis's complexity signals (math / reasoning / multi-step / creative).
_HARD = re.compile(
    r"\bsolve\b|\bintegral\b|\bequation\b|\bproof\b|\bderivative\b|\bprobability\b|"
    r"\bexplain\b|\banalyze\b|\bcompare\b|\bwhy\b|\bstep[- ]by[- ]step\b|\bpros\s+and\s+cons\b|"
    r"\btrade-?\s*offs?\b|\bevaluate\b|\band\s+also\b|\bthen\b|\bdraft\b|\bwrite\b|\bdesign\b|\bplan\b",
    re.IGNORECASE)

# Things only Claude can do here, because they use one of Hikari's tools or
# need fresh information.
_NEEDS_TOOL = re.compile(
    r"\b(weather|temperature|rain|snow|forecast|time|today|tonight|tomorrow|yesterday|date|"
    r"timer|alarm|remind|reminder|schedule|calendar|meeting|event|email|emails|mail|inbox|"
    r"reply|send|text|message|telegram|phone|call|play|pause|skip|music|song|volume|"
    r"open|close|click|type|screen|window|app|computer|pc|shut|restart|lights?|light|"
    r"remember|forget|note|news|latest|current|price|score|game|stock|search|look\s+up|"
    r"google|find|buzz|claude|code|job|watch|check|turn|set|start|stop|cancel|my|mine|"
    r"3d|print|printer|openscad|stl|whiteboard|board|mind\s?map|timeline|free.body|circuit|step\s+by\s+step|equation|solve|diagram|drawing|draw|show|clear|erase|wipe|hide|step|next|back|wire|wiring|"
    r"files?|folders?|downloads|desktop|documents|organi[sz]e|sort|tidy|rename|delete|undo|make|create|save|"
    r"spreadsheet|summari[sz]e|read|slides?|powerpoint|presentation|excel|pdf|graph|chart|plot|document|"
    # Live test bench, Nov 30: the local model answered these itself ("old chap, which article?").
    r"this|that|these|those|it|here|up|brief|breathe|article|essay|page|tab|slideshow|deck|theme|style|pretty|"
    r"prettier|repetitive|boring|quiz|test\s+me|canvas|due|homework|assignment|class|course|lecture|mouse|"
    r"pointer|cursor|arrow|model|split|youtube|brave|browser)\b",
    re.IGNORECASE)

SYSTEM = (
    config.PERSONA + "You are answering out loud in one or two short "
    "sentences, with no lists or markdown. You have no tools and no internet. If the "
    "question needs current information, his personal data, an action on his computer, "
    f"or you are not sure of the answer, reply with exactly {HANDOFF} and nothing else."
)

_off_until = 0.0


def _models(base):
    """The chat models a server has, or None if it isn't running."""
    import requests
    try:
        r = requests.get(base + "/v1/models", timeout=0.6)
        if not r.ok:
            return None
        names = [m.get("id") or "" for m in (r.json().get("data") or [])]
    except (requests.RequestException, ValueError, AttributeError):
        return None
    return [n for n in names if n and not _NOT_CHAT.search(n)]


def pick(names, wanted=""):
    """config.LOCAL_MODEL if the server has it (with or without the :latest tag), else its first chat model."""
    wanted = (wanted or "").strip()
    for n in names:
        if wanted and (n == wanted or n.split(":latest")[0] == wanted.split(":latest")[0]):
            return n
    own = [n for n in names if n.startswith("hikari-")]  # made with a bigger context (see Local model setup)
    return (own or names or [None])[0]


def detect(force=False):
    """{"url", "model", "base"} of the local model server running now, or None. Cached DETECT_EVERY s."""
    now = time.monotonic()
    if not force and now - _found["at"] < DETECT_EVERY:
        return _found["target"]
    _found["at"], target = now, None
    if (getattr(config, "LOCAL_MODEL", "") or "off") != "off":
        for base in SERVERS:
            names = _models(base)
            model = pick(names or [], getattr(config, "LOCAL_MODEL", ""))
            if model:
                target = {"url": base + "/v1/chat/completions", "model": model, "base": base}
                break
    old = _found["target"]
    if (old or {}).get("model") != (target or {}).get("model"):
        print(f"[brain] local model: {target['model'] + ' at ' + target['base'] if target else 'none running'}")
    _found["target"] = target
    return target


def enabled() -> bool:
    return time.monotonic() >= _off_until and detect() is not None


def is_easy(text: str) -> bool:
    text = (text or "").strip()
    words = text.split()
    if re.search(r"[\u0620-\u064a]", text):
        return False   # small local models answer Arabic badly: the free cloud brains do it well
    return (0 < len(words) <= MAX_WORDS and not _HARD.search(text)
            and not _NEEDS_TOOL.search(text))


def should_use(text: str, followup=False, note="") -> bool:
    return enabled() and not followup and not note and is_easy(text)


def failed(e: Exception):
    """Ollama isn't running or broke: use Claude for a while."""
    global _off_until
    _off_until = time.monotonic() + RETRY_MINUTES * 60
    print(f"[brain] local model failed ({type(e).__name__}: {str(e)[:120]}); "
          f"using Claude for {RETRY_MINUTES} minutes")


# A cold Ollama (model not in memory yet) once took 47 s to say "You're welcome" (Dec 7 log).
# Give up after this long without a word and let the free cloud models answer instead.
FIRST_WORD_SECONDS = 12


def target() -> dict:
    t = detect() or {"url": URL, "model": getattr(config, "LOCAL_MODEL", "")}
    return {"url": t["url"], "model": t["model"], "timeout": (4, FIRST_WORD_SECONDS),
            "extra": {"reasoning_effort": "none"}}   # thinking makes a spoken answer ~13x slower


def model_name() -> str:
    return (detect() or {}).get("model") or getattr(config, "LOCAL_MODEL", "") or ""


def brain_target():
    """The local model as a full brain (tools on) for providers.order(), or None."""
    t = detect() if time.monotonic() >= _off_until else None
    if not t:
        return None
    return {"url": t["url"], "model": t["model"], "who": f"local {t['model']}", "rest_key": "local:" + t["model"],
            "tools": True, "short_tools": True, "max_tokens": 1024, "extra": {"reasoning_effort": "none"}, "timeout": (4, 30),
            "headers": {"Authorization": "Bearer local"}}


def handed_off(text: str) -> bool:
    t = text.strip().lower()
    return not t or t.startswith(HANDOFF[:-1]) or "[claude" in t
