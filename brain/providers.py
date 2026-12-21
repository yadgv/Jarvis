"""Which brain answers, cheapest first (config.BRAIN_ORDER).

  groq        Groq's free API (console.groq.com): fast open models with tool use.
              Each model has its own free limits, so when one is rate-limited
              the next in GROQ_MODELS takes over.
  cerebras, sambanova, gemini, mistral, github, nvidia, zai, cloudflare, cohere
              More free APIs with the same OpenAI-style format, each used only
              when its key is in .env (see FREE below).
  openrouter  OpenRouter's free models (50 requests a day).
  claude      Claude, paid: the last resort. Screen control and looking at
              the screen always use Claude.

A brain that fails before saying anything is rested for a while and the next
one answers instead, so a busy free model never leaves him without a reply."""
import re
import time

import config
from brain import backup

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
# Free OpenAI-style providers: (url, config key name, config models list name).
FREE = {
    "groq": (GROQ_URL, "GROQ_API_KEY", "GROQ_MODELS"),
    "cerebras": ("https://api.cerebras.ai/v1/chat/completions", "CEREBRAS_API_KEY", "CEREBRAS_MODELS"),
    "sambanova": ("https://api.sambanova.ai/v1/chat/completions", "SAMBANOVA_API_KEY", "SAMBANOVA_MODELS"),
    "cloudflare": ("https://api.cloudflare.com/client/v4/accounts/{account}/ai/v1/chat/completions",
                   "CLOUDFLARE_API_TOKEN", "CLOUDFLARE_MODELS"),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai/chat/completions", "GEMINI_API_KEY",
               "GEMINI_MODELS"),
    "mistral": ("https://api.mistral.ai/v1/chat/completions", "MISTRAL_API_KEY", "MISTRAL_MODELS"),
    "github": ("https://models.github.ai/inference/chat/completions", "GITHUB_MODELS_TOKEN", "GITHUB_MODELS"),
    "nvidia": ("https://integrate.api.nvidia.com/v1/chat/completions", "NVIDIA_API_KEY", "NVIDIA_MODELS"),
    "zai": ("https://api.z.ai/api/paas/v4/chat/completions", "ZAI_API_KEY", "ZAI_MODELS"),
    "cohere": ("https://api.cohere.ai/compatibility/v1/chat/completions", "COHERE_API_KEY", "COHERE_MODELS"),
}
_empty = {}    # key -> how many empty replies in a row (rests grow: 2 min, 8 min, 32 min, 1 h)
_resting = {}  # name or model -> time.monotonic() when it may be tried again
_told = set()
# Recent results per model and provider: [(time.monotonic(), ok, seconds)]. Rests handle hard
# failures; this moves flaky or slow brains (timeouts, empty answers, 10 s replies) behind
# steady ones for a while, without touching config.BRAIN_ORDER.
_score = {}
SCORE_WINDOW = 30 * 60
SLOW_SECONDS = 8.0


def record(key, ok, seconds=0.0, provider=None):
    """Note how a brain did this turn (called by brain.llm after each try)."""
    now = time.monotonic()
    for k in filter(None, (key, provider)):
        log = [x for x in _score.get(k, []) if now - x[0] < SCORE_WINDOW][-9:]
        log.append((now, bool(ok), float(seconds or 0)))
        _score[k] = log


def penalty(key) -> float:
    """Recent trouble: 1 per failure, 0.5 per slow answer, within the last half hour. Under 2 is ignored."""
    now = time.monotonic()
    p = sum((0.5 if s > SLOW_SECONDS else 0.0) if ok else 1.0
            for t, ok, s in _score.get(key, []) if now - t < SCORE_WINDOW)
    return p if p >= 2 else 0.0


def _steady_first(items, key):
    return sorted(items, key=lambda x: penalty(key(x)))   # stable: same order when all are fine


def resting(key) -> bool:
    return time.monotonic() < _resting.get(key, 0)


def rest(key, e: Exception):
    """Rest a model/provider after an error, for as long as the error suggests."""
    status = getattr(e, "status", None) or getattr(e, "status_code", None)
    text = str(e).lower()
    wait = getattr(e, "retry_after", None)
    if wait is None:
        m = re.search(r"try again in (?:(\d+)m)?([\d.]+)s", text)
        if m:
            wait = int(m.group(1) or 0) * 60 + float(m.group(2))
    if status == 402 or (status != 429 and ("subscription" in text or "billing" in text)):
        # (Gemini's free-tier 429 says "check your plan and billing details": that's a rate limit.)
        seconds = 24 * 3600                  # needs a (free) plan turned on: skip it for the day
        if key.split(":")[0] not in _told:
            _told.add(key.split(":")[0])
            how = (" For Mistral: console.mistral.ai > Billing > choose the free 'Experiment' plan."
                   if key.startswith("mistral") else "")
            print(f"[brain] {key.split(':')[0]} says the account has no plan for its API.{how} "
                  "Skipping it for today.")
    elif status in (401, 403):
        seconds = 3600                       # bad key: don't keep hammering it
    elif status == 404 or "does not exist" in text or "decommissioned" in text:
        seconds = 24 * 3600                  # the model is gone (retired): skip it for the day
    elif status == 413 or "too large" in text or "context" in text and "length" in text:
        seconds = 0                          # this request was too big; the next may fit
    elif status == 429 or "rate limit" in text:
        seconds = min(3600, (wait or 60) + 1)
        if "per day" in text or "tokens per day" in text or "requests per day" in text:
            seconds = 3600
    elif status == "empty" or "no answer in the reply" in text:
        # A 200 with nothing in it ("OK"): it keeps doing it, so rest it longer each time.
        _empty[key] = _empty.get(key, 0) + 1
        seconds = min(3600, 120 * 4 ** (_empty[key] - 1))
    else:
        seconds = 60
    if seconds:
        _resting[key] = time.monotonic() + seconds
    print(f"[brain] {key} failed ({str(e)[:140]}); "
          + (f"resting it {seconds:.0f}s" if seconds else "trying the next one"))


def groq_available() -> bool:
    return bool(getattr(config, "GROQ_API_KEY", None))


def has_key(name) -> bool:
    if name == "cloudflare" and not getattr(config, "CLOUDFLARE_ACCOUNT_ID", None):
        return False
    return name in FREE and bool(getattr(config, FREE[name][1], None))


def is_free(name) -> bool:
    """A no-cost brain: a free cloud provider, or the model running on this PC ("local")."""
    return name in FREE or name == "local"


def free_targets(name, small=False, models=None):
    """The models to try for one free provider, skipping rested ones. Rest keys are "provider:model"
    (plain model names for Groq)."""
    if name == "local":
        from brain import local_llm
        t = local_llm.brain_target()
        return [t] if t and not resting(t["rest_key"]) else []
    if name == "groq":
        return groq_targets(small=small, models=models)
    if not has_key(name):
        return []
    url, key_name, models_name = FREE[name]
    url = url.replace("{account}", str(getattr(config, "CLOUDFLARE_ACCOUNT_ID", "") or ""))
    out = []
    for m in getattr(config, models_name, []):
        key = f"{name}:{m}"
        if resting(key):
            continue
        extra = {}
        if name in ("cerebras", "gemini", "sambanova", "cloudflare") and ("gpt-oss" in m or "gemini" in m):
            extra = {"reasoning_effort": "low"}   # quick answers for voice
        out.append({"url": url, "model": m, "who": f"{name.title()} {m}", "rest_key": key, "tools": True,
                    "short_tools": True, "max_tokens": 1024, "extra": extra, "drop_empty_params": name == "gemini",
                    "timeout": (4, 15), "headers": _headers(name, getattr(config, key_name))})
    return _steady_first(out, lambda t: t["rest_key"])


def _headers(name, key):
    headers = {"Authorization": f"Bearer {key}"}
    if name == "github":
        # GitHub Models' documented headers; without them it has answered a bare "OK".
        headers.update({"X-GitHub-Api-Version": "2022-11-28", "Content-Type": "application/json"})
    return headers


def groq_targets(small=False, models=None):
    """Groq models to try in order, skipping rested ones. models: try these first."""
    models = (list(models or []) + list(getattr(config, "GROQ_SMALL_MODELS", []) if small else [])
              + list(config.GROQ_MODELS))
    seen, out = set(), []
    for m in models:
        if m in seen or resting(m):
            continue
        seen.add(m)
        extra = {"reasoning_effort": "low"} if m.startswith("openai/gpt-oss") else {}
        if m.startswith("qwen/"):
            extra = {"reasoning_format": "hidden"}  # its thinking was being spoken aloud
        out.append({"url": GROQ_URL, "model": m, "who": f"Groq {m}", "rest_key": m, "tools": True, "short_tools": True,
                    "lean": m in getattr(config, "GROQ_LEAN_MODELS", ()),
                    "max_tokens": 1024, "extra": extra,
                    "headers": {"Authorization": f"Bearer {config.GROQ_API_KEY}"}})
    return _steady_first(out, lambda t: t["rest_key"])


def order():
    """The brains to try this turn, in order."""
    names = [n.lower() for n in getattr(config, "BRAIN_ORDER", ["groq", "openrouter", "claude"])]
    if getattr(config, "LOCAL_FIRST", False):
        names = ["local"] + [n for n in names if n != "local"]
    out = []
    for n in names:
        if n == "local":
            from brain import local_llm
            if local_llm.brain_target():
                out.append(n)
        elif n == "groq" and groq_available():
            out.append(n)
        elif n in FREE and has_key(n):
            out.append(n)
        elif n == "openrouter" and backup.available() and not resting("openrouter"):
            out.append(n)
        elif n == "claude" and config.ANTHROPIC_API_KEY:
            out.append(n)
    # Free providers swap places among themselves when one has been flaky; OpenRouter and Claude keep theirs.
    slots = [i for i, n in enumerate(out) if n in FREE]
    for i, n in zip(slots, _steady_first([out[i] for i in slots], lambda n: n)):
        out[i] = n
    return out
