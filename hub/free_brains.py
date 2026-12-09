"""The free cloud brains for the room hub and the helper Nano, with hedged requests for speed.

Tried in order (OpenAI-style chat). If the one being asked hasn't answered within HEDGE_AFTER seconds,
the next one is asked too and whichever answers first wins (at most two in flight), so one slow
provider never makes Hikari slow. A brain that fails is rested (5 min after a 429, else 1 min).
Claude is never here: it's paid. Python 3.8 (the Nanos)."""
import queue
import re
import threading
import time

import requests

# (key name, url, models). {CLOUDFLARE_ACCOUNT_ID} in a url is filled from the keys.
FREE = [
    ("GROQ_API_KEY", "https://api.groq.com/openai/v1/chat/completions", ["openai/gpt-oss-120b", "openai/gpt-oss-20b"]),
    ("CEREBRAS_API_KEY", "https://api.cerebras.ai/v1/chat/completions", ["gpt-oss-120b"]),
    ("SAMBANOVA_API_KEY", "https://api.sambanova.ai/v1/chat/completions", ["gpt-oss-120b"]),
    ("GEMINI_API_KEY", "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
     ["gemini-flash-latest", "gemini-flash-lite-latest"]),
    ("MISTRAL_API_KEY", "https://api.mistral.ai/v1/chat/completions", ["mistral-small-latest"]),
    ("GITHUB_MODELS_TOKEN", "https://models.github.ai/inference/chat/completions", ["openai/gpt-4.1-mini"]),
    ("NVIDIA_API_KEY", "https://integrate.api.nvidia.com/v1/chat/completions", ["meta/llama-3.3-70b-instruct"]),
    ("ZAI_API_KEY", "https://api.z.ai/api/paas/v4/chat/completions", ["glm-4.7-flash"]),
    ("CLOUDFLARE_API_TOKEN",
     "https://api.cloudflare.com/client/v4/accounts/{CLOUDFLARE_ACCOUNT_ID}/ai/v1/chat/completions",
     ["@cf/openai/gpt-oss-120b"]),
    ("COHERE_API_KEY", "https://api.cohere.ai/compatibility/v1/chat/completions", ["command-a-03-2025"]),
    ("OPENROUTER_API_KEY", "https://openrouter.ai/api/v1/chat/completions", ["nvidia/nemotron-3.5-super-vl:free"]),
]
KEY_NAMES = tuple(k for k, _, _ in FREE) + ("CLOUDFLARE_ACCOUNT_ID",)
HEDGE_AFTER = 2.5   # seconds before a second brain is asked too
TOTAL = 25.0        # give up after this long


def url_for(url, keys):
    if "{CLOUDFLARE_ACCOUNT_ID}" in url:
        acct = (keys or {}).get("CLOUDFLARE_ACCOUNT_ID")
        return url.replace("{CLOUDFLARE_ACCOUNT_ID}", acct) if acct else None
    return url


def targets(keys, rest=None, now=None):
    """[(key name, url, model)] to try, in order, skipping missing keys and rested models."""
    rest, now = rest or {}, now or time.time()
    out = []
    for key_name, url, models in FREE:
        url = url_for(url, keys)
        if not (keys or {}).get(key_name) or not url:
            continue
        out += [(key_name, url, m) for m in models if now >= rest.get(m, 0)]
    return out


def ask(key, url, model, messages, max_tokens=400, timeout=(4, 20)):
    """One brain's reply (markdown stripped); raises on any failure or an empty reply."""
    body = {"model": model, "messages": messages, "max_tokens": max_tokens}
    if "gpt-oss" in model or "gemini" in model:
        body["reasoning_effort"] = "low"
    r = requests.post(url, json=body, timeout=timeout, headers={"Authorization": "Bearer " + key})
    if r.status_code != 200:
        raise RuntimeError("{} {}".format(r.status_code, r.text[:120]))
    reply = (r.json()["choices"][0]["message"].get("content") or "").strip()
    if not reply:
        raise RuntimeError("empty reply")
    return re.sub(r"[*#`_]", "", reply)


def first_reply(messages, keys, rest=None, log=print, hedge_after=HEDGE_AFTER, total=TOTAL,
                max_tokens=400, asker=None):
    """(reply, model) from the first free brain to answer, or (None, None). rest: model -> time it may be
    tried again (updated here). asker: stands in for ask() in tests."""
    rest = rest if rest is not None else {}
    asker = asker or ask
    todo = targets(keys, rest)
    if not todo:
        return None, None
    done = queue.Queue()

    def run(t):
        key_name, url, model = t
        try:
            done.put((model, asker(keys[key_name], url, model, messages, max_tokens), None))
        except Exception as e:  # noqa: BLE001  (any failure: the next brain answers)
            done.put((model, None, e))

    end, flying, i = time.time() + total, 0, 0
    while True:
        if i < len(todo) and flying < 2:
            threading.Thread(target=run, args=(todo[i],), daemon=True).start()
            i, flying = i + 1, flying + 1
        left = end - time.time()
        if left <= 0:
            return None, None
        try:
            model, reply, err = done.get(timeout=min(left, hedge_after) if i < len(todo) else left)
        except queue.Empty:
            if i >= len(todo) and flying == 0:
                return None, None
            continue  # slow: the loop asks the next one too
        flying -= 1
        if reply:
            return reply, model
        log("brain {} failed: {}".format(model, err))
        rest[model] = time.time() + (300 if "429" in str(err) else 60)
        if i >= len(todo) and flying == 0:
            return None, None
