"""The hub looking at a webcam picture with a free vision model (no PC needed): "what's this?", "read this".

Gemini's free tier first (GEMINI_API_KEY), then Groq's free vision model (GROQ_API_KEY). Models can be
changed in keys.env: HUB_GEMINI_VISION_MODEL, HUB_GROQ_VISION_MODEL. The picture is sent once and never saved.
Runs on Python 3.8 (the Nano)."""
import base64

import requests

GEMINI = "https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent"
GROQ = "https://api.groq.com/openai/v1/chat/completions"
SYSTEM = ("You are Hikari, a voice assistant looking through the room webcam for ziad. Answer in one to three "
          "short spoken sentences, no markdown. If asked to read something, read the text exactly. Call him sir.")


def gemini(pic, question, keys, log=print):
    key = keys.get("GEMINI_API_KEY")
    if not key:
        return None
    body = {"system_instruction": {"parts": [{"text": SYSTEM}]},
            "contents": [{"parts": [{"text": question},
                                    {"inline_data": {"mime_type": "image/jpeg",
                                                     "data": base64.b64encode(pic).decode("ascii")}}]}],
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": 300}}
    model = keys.get("HUB_GEMINI_VISION_MODEL") or "gemini-flash-latest"
    try:
        r = requests.post(GEMINI.format(model), json=body, timeout=(4, 25), headers={"x-goog-api-key": key})
        if not r.ok:
            log("Gemini vision:", r.status_code, r.text[:100])
            return None
        parts = (((r.json().get("candidates") or [{}])[0].get("content") or {}).get("parts") or [])
        return " ".join(p.get("text", "") for p in parts).strip() or None
    except (requests.RequestException, ValueError, IndexError, AttributeError) as e:
        log("Gemini vision failed:", e)
        return None


def groq(pic, question, keys, log=print):
    key = keys.get("GROQ_API_KEY")
    if not key:
        return None
    url = "data:image/jpeg;base64," + base64.b64encode(pic).decode("ascii")
    # llama-4-scout was retired on Groq; qwen3.8-27b sees images (tested Dec 21).
    body = {"model": keys.get("HUB_GROQ_VISION_MODEL") or "qwen/qwen3.8-27b",
            "max_tokens": 300, "temperature": 0.2, "reasoning_effort": "none",
            "messages": [{"role": "system", "content": SYSTEM},
                         {"role": "user", "content": [{"type": "text", "text": question},
                                                      {"type": "image_url", "image_url": {"url": url}}]}]}
    try:
        r = requests.post(GROQ, json=body, timeout=(4, 25), headers={"Authorization": "Bearer " + key})
        if not r.ok:
            log("Groq vision:", r.status_code, r.text[:100])
            return None
        return r.json()["choices"][0]["message"]["content"].strip() or None
    except (requests.RequestException, ValueError, KeyError, IndexError) as e:
        log("Groq vision failed:", e)
        return None


def look(pic, question, keys, log=print, order=(gemini, groq)):
    """The first free model's answer about the picture, or a sentence saying why there's none."""
    if not pic:
        return "I couldn't get a picture from the camera, sir."
    question = (question or "What's this?").strip()[:300]
    for fn in order:
        reply = fn(pic, question, keys, log)
        if reply:
            return reply
    if not (keys.get("GEMINI_API_KEY") or keys.get("GROQ_API_KEY")):
        return "I need GEMINI_API_KEY or GROQ_API_KEY in keys.env to look at pictures, sir."
    return "The free vision models didn't answer just now, sir. Try again in a minute."
