"""Make a picture from a sentence (like Muse Image), free only.

'Hikari, make me a picture of a cat in a spacesuit.' Tries Cloudflare Workers
AI (FLUX schnell, free daily allowance) when its keys are in .env, then
Pollinations' keyless endpoint (throttled, may add a small watermark). Saved to
Pictures/Hikari and opened (or sent to his phone when asked from Telegram).
No paid image models.
"""
import base64
import os
import re
import time
from urllib.parse import quote

import requests

import config

CF_MODEL = "@cf/black-forest-labs/flux-1-schnell"
POLLINATIONS = "https://image.pollinations.ai/prompt/{}"
SIZES = {"square": (1024, 1024), "wide": (1344, 768), "tall": (768, 1344)}


def _cloudflare(prompt, size):
    token, account = getattr(config, "CLOUDFLARE_API_TOKEN", None), getattr(config, "CLOUDFLARE_ACCOUNT_ID", None)
    if not (token and account):
        return None
    r = requests.post(f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{CF_MODEL}",
                      headers={"Authorization": f"Bearer {token}"}, json={"prompt": prompt, "steps": 6},
                      timeout=90)
    r.raise_for_status()
    return base64.b64decode(r.json()["result"]["image"])


def _pollinations(prompt, size):
    w, h = SIZES.get(size, SIZES["square"])
    r = requests.get(POLLINATIONS.format(quote(prompt[:900])), timeout=120,
                     params={"width": w, "height": h, "nologo": "true", "model": "flux"})
    r.raise_for_status()
    if not r.headers.get("content-type", "image").startswith("image"):
        raise RuntimeError("didn't send a picture")
    return r.content


def _folder():
    path = os.path.join(os.path.expanduser("~"), "Pictures", "Hikari")
    os.makedirs(path, exist_ok=True)
    return path


def _open(path):
    try:
        if os.name == "nt":
            os.startfile(path)  # noqa: S606  (his own picture, in his Pictures folder)
    except OSError as e:
        print(f"[images] couldn't open {path}: {e}")


def why(e) -> str:
    """A failure in words he can act on (spoken, so no codes or URLs)."""
    code = getattr(getattr(e, "response", None), "status_code", None)
    if code == 429:
        return "the free picture service is busy right now"
    if code in (401, 403):
        return "the picture service turned down the key"
    if code and code >= 500:
        return "the free picture service is down"
    if isinstance(e, requests.Timeout):
        return "the free picture service took too long"
    if isinstance(e, requests.ConnectionError):
        return "I couldn't reach the picture service; is the internet up?"
    return "the picture service sent back something that wasn't a picture"


# "Make me a cat picture", "draw a cat", "generate an image of a cat": run make_image straight away
# (Dec 10: a free model answered "Sorry, I can't whip up images" instead of using the tool).
_KIND = r"(?:picture|pic|image|photo|drawing|painting|wallpaper|illustration|artwork|art)"
_MAKE = r"(?:make|create|generate|draw|paint|design|produce|give)"
_OF = re.compile(r"^(?:can you |could you |would you |hey hikari |hikari |nour )?" + _MAKE + r" (?:me |us )?"
                 r"(?:an? |some )?(?:\w+ ){0,2}?" + _KIND + r"s? (?:of|showing|with) (.+)$")
_BEFORE = re.compile(r"^(?:can you |could you |would you |hey hikari |hikari |nour )?" + _MAKE + r" (?:me |us )?"
                     r"(?:an? |some )?(.+?) " + _KIND + r"s?$")
_DRAW = re.compile(r"^(?:can you |could you |would you |hey hikari |hikari |nour )?(?:draw|paint) (?:me |us )?"
                   r"((?:an? |some |the )?.+)$")
# Things the whiteboard draws (diagrams), and "a picture of my screen" (that's a screenshot).
_NOT_ART = re.compile(r"\b(?:diagram|chart|graph|plot|schematic|circuit|wiring|wire|mind ?map|timeline|flow ?chart|"
                      r"board|whiteboard|free[- ]body|forces?|equation|y ?=|step by step|how to|layout|table|"
                      r"arduino|servo|led|resistor|breadboard|sensor|motor|transistor|capacitor|pinout|triangle|vector|axis|"
                      r"screen|screenshot|this|that|it)\b")


def parse(t: str):
    """("make_image", {"prompt": ...}) for a plain picture request (lower-case text), else None."""
    t = (t or "").strip().lower()
    for rx in (_OF, _BEFORE, _DRAW):
        m = rx.match(t)
        if m:
            what = m.group(1).strip()
            if not what or _NOT_ART.search(what) or len(what) > 300:
                return None
            if rx is _BEFORE and not re.search(r"\b(?:an?|some)\b", t.split(what)[0] + " "):
                return None   # "make the picture" / "make my picture": not a new one
            return "make_image", {"prompt": what}
    return None


def draw(prompt, size="square"):
    """(PNG/JPEG bytes or None, [reasons it failed]) from the free picture services."""
    data, errors = None, []
    for name, fn in (("Cloudflare", _cloudflare), ("Pollinations", _pollinations)):
        try:
            data = fn(prompt, size)
        except Exception as e:  # noqa: BLE001
            errors.append(why(e))
            print(f"[images] {name} failed: {e}")
        if data:
            print(f"[images] {name} drew it (free)")
            break
    return data, errors


def folder(sub=""):
    """Pictures/Hikari (or a folder inside it), created if needed."""
    path = os.path.join(_folder(), sub) if sub else _folder()
    os.makedirs(path, exist_ok=True)
    return path


def make_image(a):
    prompt = (a.get("prompt") or "").strip()
    if not prompt:
        return "What should the picture show?"
    size = a.get("shape") or "square"
    data, errors = draw(prompt, size)
    if not data:
        reason = errors[-1] if errors else "no picture came back"
        return f"I couldn't make the picture, sir: {reason}. Try again in a minute."
    name = re.sub(r"[^\w\- ]", "", prompt)[:50].strip() or "picture"
    path = os.path.join(_folder(), f"{time.strftime('%Y-%m-%d %H%M')} {name}.png")
    with open(path, "wb") as f:
        f.write(data)
    if a.get("to_phone"):
        try:
            import telegram_bot
            telegram_bot.send_file(path, prompt[:200])
            return "Done, sir. I sent the picture to your phone."
        except Exception as e:  # noqa: BLE001
            print(f"[images] phone: {e}")
    _open(path)
    return f"Done, sir. It's open, and saved in Pictures/Hikari as {os.path.basename(path)}."


SKILLS = [
    {
        "name": "make_image",
        "description": ("Make a picture/image/drawing/wallpaper from a description (AI image, free). Not for "
                        "diagrams (whiteboard) or 3D parts (make_3d_model). Write a vivid English prompt."),
        "parameters": {
            "type": "object",
            "properties": {
                "prompt": {"type": "string"},
                "shape": {"type": "string", "enum": ["square", "wide", "tall"]},
                "to_phone": {"type": "boolean", "description": "send it to his phone (true when he's on Telegram)"},
            },
            "required": ["prompt"],
        },
        "run": make_image,
    },
]
