"""Extra speech-to-text for the room hub, used when Groq's free Whisper is resting (PC off or not).

Order in nano_hub.transcribe(): Groq Whisper -> Cloudflare Whisper large-v3-turbo (free daily quota,
CLOUDFLARE_API_TOKEN + CLOUDFLARE_ACCOUNT_ID) -> the helper Nano -> Gemini audio (GEMINI_API_KEY, not for
name spots) -> local Whisper (base.en, or tiny.en for name spots / low RAM).

VOCAB is a short hint of words Whisper gets wrong (his names, the room's gear). It's only given for a request
after a wake: on name spots a hint made Whisper invent "Nour."/"Hikari." from noise (Dec 8).
Python 3.8, stdlib + requests.
"""
import base64
import re

import requests

VOCAB = "Hikari, Nour, Govee, Telegram, Canvas, Courtice, Fajr, Dhuhr, Asr, Maghrib, Isha."
CF_STT = "https://api.cloudflare.com/client/v4/accounts/{}/ai/run/@cf/openai/whisper-large-v3-turbo"
GEMINI_STT = "https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent"
GEMINI_ASK = ("Transcribe this short voice command to a home assistant called Hikari (or Nour in Arabic) "
              "exactly as spoken, in the language spoken. Reply with only the words. If there is no clear "
              "speech, reply with nothing.")
LOCAL_MODEL = "base.en"     # better than tiny.en, ~150 MB, ~1-2 s for a short command on the Nano's CPU
SPOT_MODEL = "tiny.en"      # name spots: fast
MIN_FREE_MB = 350           # less free RAM than this: use tiny.en (don't starve the hub)


def echoes_hint(text):
    """Whisper sometimes 'hears' the hint itself in noise: a list of our vocabulary words isn't him."""
    words = re.findall(r"[a-z']+", (text or "").lower())
    vocab = set(re.findall(r"[a-z']+", VOCAB.lower()))
    return len(words) >= 3 and sum(w in vocab for w in words) >= len(words) - 1


def _clean(text):
    text = (text or "").strip()
    return "" if echoes_hint(text) else text


def cloudflare(wav, keys, spot=False, log=print):
    """Cloudflare Workers AI Whisper. The text, '' for silence, None when it isn't set up or failed."""
    token, acct = keys.get("CLOUDFLARE_API_TOKEN"), keys.get("CLOUDFLARE_ACCOUNT_ID")
    if not (token and acct):
        return None
    body = {"audio": base64.b64encode(wav).decode("ascii"), "task": "transcribe"}
    if not spot:
        body["initial_prompt"] = VOCAB
    try:
        r = requests.post(CF_STT.format(acct), json=body, timeout=(3, 12),
                          headers={"Authorization": "Bearer " + token})
        if not r.ok:
            log("Cloudflare Whisper:", r.status_code, r.text[:100])
            return None
        return _clean((r.json().get("result") or {}).get("text"))
    except (requests.RequestException, ValueError) as e:
        log("Cloudflare Whisper failed:", e)
        return None


def gemini(wav, keys, log=print):
    """Gemini's free tier hearing the clip. The text, '' for silence, None when not set up or failed."""
    key = keys.get("GEMINI_API_KEY")
    if not key:
        return None
    body = {"contents": [{"parts": [{"text": GEMINI_ASK},
                                    {"inline_data": {"mime_type": "audio/wav",
                                                     "data": base64.b64encode(wav).decode("ascii")}}]}],
            "generationConfig": {"temperature": 0}}
    model = keys.get("HUB_GEMINI_STT_MODEL") or "gemini-flash-lite-latest"
    try:
        r = requests.post(GEMINI_STT.format(model), json=body, timeout=(3, 12),
                          headers={"x-goog-api-key": key})
        if not r.ok:
            log("Gemini hearing:", r.status_code, r.text[:100])
            return None
        parts = (((r.json().get("candidates") or [{}])[0].get("content") or {}).get("parts") or [])
        text = " ".join(p.get("text", "") for p in parts).strip().strip('"')
        return _clean(text)
    except (requests.RequestException, ValueError, IndexError, AttributeError) as e:
        log("Gemini hearing failed:", e)
        return None


def free_mb():
    """MemAvailable in MB (Linux), or a big number when unknown."""
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) // 1024
    except (OSError, ValueError, IndexError):
        pass
    return 1 << 20


def local_model(keys, spot=False):
    """Which local Whisper to load: base.en normally (HUB_LOCAL_STT_MODEL overrides), tiny.en for spots or
    when RAM is short."""
    if spot or free_mb() < MIN_FREE_MB:
        return SPOT_MODEL
    return keys.get("HUB_LOCAL_STT_MODEL") or LOCAL_MODEL
