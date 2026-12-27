"""Text Hikari on Telegram while the PC is off: the room hub answers instead.

Uses the same bot as the PC (TELEGRAM_BOT_TOKEN and TELEGRAM_ALLOWED_IDS, from keys.env or pairing).
While PC Hikari is up, the PC's bot answers and the hub stays quiet. Telegram lets only one
reader at a time, so if the hub gets "Conflict" it backs off and leaves it to the PC.
Text and voice notes (heard with Groq Whisper). Runs on Python 3.8 (the Nano)."""
import time

import requests

API = "https://api.telegram.org"


def allowed_ids(keys):
    raw = str(keys.get("TELEGRAM_ALLOWED_IDS") or "").replace(",", " ").split()
    return {int(x) for x in raw if x.lstrip("-").isdigit()}


def call(token, method, http_timeout=15, **params):
    r = requests.post("{}/bot{}/{}".format(API, token, method), json=params, timeout=http_timeout)
    data = r.json()
    if not data.get("ok"):
        raise RuntimeError("{} {}".format(data.get("error_code", r.status_code), data.get("description", "")))
    return data["result"]


def send(token, chat, text):
    for i in range(0, max(1, len(text)), 4000):
        call(token, "sendMessage", chat_id=chat, text=text[i:i + 4000] or "...")


def send_photo(token, chat, jpeg, caption=""):
    """A JPEG (bytes) to his chat; nothing is written to disk."""
    r = requests.post("{}/bot{}/sendPhoto".format(API, token), data={"chat_id": chat, "caption": caption[:1000]},
                      files={"photo": ("snapshot.jpg", jpeg, "image/jpeg")}, timeout=30)
    data = r.json()
    if not data.get("ok"):
        raise RuntimeError("{} {}".format(data.get("error_code", r.status_code), data.get("description", "")))
    return data["result"]


def voice_text(token, file_id, groq_key, stt_url):
    """A voice note as text (Groq Whisper takes Telegram's .ogg as it is)."""
    path = call(token, "getFile", file_id=file_id)["file_path"]
    audio = requests.get("{}/file/bot{}/{}".format(API, token, path), timeout=30).content
    r = requests.post(stt_url, timeout=(3, 30), headers={"Authorization": "Bearer " + groq_key},
                      files={"file": ("voice.ogg", audio, "audio/ogg")}, data={"model": "whisper-large-v3-turbo"})
    return (r.json().get("text") or "").strip() if r.ok else ""


def why(e, token=""):
    """An error for the log: one short line without the bot token (requests puts the whole address in its errors)."""
    text = "{}: {}".format(type(e).__name__, e)
    return (text.replace(token, "<token>") if token else text)[:160]


def handle(update, keys, answer, log, stt_url="", private=None):
    """Answer one message. The reply sent, or None. private(text): keep this one out of the log."""
    token = keys.get("TELEGRAM_BOT_TOKEN")
    msg = update.get("message") or {}
    chat, sender = (msg.get("chat") or {}).get("id"), (msg.get("from") or {}).get("id")
    if chat is None or sender not in allowed_ids(keys):
        return None
    text = (msg.get("text") or "").strip()
    voice = msg.get("voice") or msg.get("audio")
    if not text and voice and keys.get("GROQ_API_KEY"):
        try:
            text = voice_text(token, voice["file_id"], keys["GROQ_API_KEY"], stt_url)
        except Exception as e:
            log("telegram voice note failed: {}".format(why(e, token)))
    if not text:
        return None
    if text.startswith("/start"):
        reply = "Hikari here, from the room hub. The PC's off, but I can do lights, music, routines and questions."
    else:
        try:
            call(token, "sendChatAction", chat_id=chat, action="typing")
        except Exception:
            pass
        log("You (phone):", "(Lock-in)" if private and private(text) else text)
        try:
            reply = answer(text) or "Done, sir."
        except Exception as e:
            log("telegram answer failed: {}".format(why(e, token)))
            reply = "Sorry sir, something went wrong on the hub."
    send(token, chat, reply)
    return reply


def loop(get_keys, pc_up, answer, log, stt_url="", sleep=time.sleep, private=None):
    """Poll Telegram while the PC is off. Never returns."""
    offset, said, conflicts, failing = None, False, 0, False
    while True:
        keys = get_keys()
        token = keys.get("TELEGRAM_BOT_TOKEN")
        if not token or not allowed_ids(keys) or pc_up():
            sleep(10)
            continue
        if not said:
            log("telegram: answering your phone while the PC is off")
            said = True
        try:
            params = {"timeout": 20, "allowed_updates": ["message"]}
            if offset is not None:
                params["offset"] = offset
            updates = call(token, "getUpdates", http_timeout=30, **params)
            conflicts = 0
            if failing:
                log("telegram: working again")
                failing = False
            for u in updates:
                offset = u["update_id"] + 1
                try:
                    handle(u, keys, answer, log, stt_url, private)
                except Exception as e:
                    log("telegram: couldn't answer: {}".format(why(e, token)))
        except Exception as e:
            if "409" in str(e):
                # The PC's bot is reading, even if pairing doesn't show the PC as up. Each try knocks the PC's
                # reader off once, so wait longer every time: 2, 4, 8 ... up to 60 minutes.
                conflicts += 1
                if conflicts == 1:
                    log("telegram: the PC is answering the bot; backing off")
                sleep(min(3600, 120 * 2 ** (conflicts - 1)))
            else:
                if not failing:  # once per outage: 14 hours without internet wrote this line every 15 s (Dec 27)
                    log("telegram: {} (trying again quietly)".format(why(e, token)))
                    failing = True
                sleep(15)
