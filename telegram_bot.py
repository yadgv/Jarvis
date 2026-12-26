"""Talk to Hikari from your phone through a private Telegram bot.

Setup (once):
  1. In Telegram, message @BotFather, send /newbot, pick a name, and copy the token.
  2. Add to .env:   TELEGRAM_BOT_TOKEN=123456:ABC...
  3. Start Hikari and message your bot. It answers with your Telegram user ID;
     add it to .env as TELEGRAM_ALLOWED_IDS=123456789 and restart Hikari.
Only the IDs in TELEGRAM_ALLOWED_IDS get answers; everyone else is ignored.
Text and voice notes both work (voice notes are transcribed on the PC).
Hikari must be running on the PC for the bot to answer.
"""
import os
import tempfile
import threading
import time

import requests

import config
from brain import network
from quiet import quiet  # noqa: E402  (ignored errors, printed with HIKARI_DEBUG=1)

OFFLINE_CHECK_SECONDS = 15  # while the internet is down, how often to look again

API = "https://api.telegram.org"
PHONE_NOTE = ("[Sent from his phone by Telegram: he may not be at the PC. Your reply is shown as text, "
              "so it can be a little longer and may use short lists; no markdown symbols. "
              "A picture he asks for: make_image with to_phone.]\n")
# Can't be undone from a phone: switching Hikari off would leave nothing to answer.
PHONE_EXCLUDE = ("shut_down",)
_session = requests.Session()


def _token():
    return getattr(config, "TELEGRAM_BOT_TOKEN", None)


def _allowed():
    ids = getattr(config, "TELEGRAM_ALLOWED_IDS", "") or ""
    return {int(x) for x in str(ids).replace(",", " ").split() if x.strip().lstrip("-").isdigit()}


def _call(method, http_timeout=15, **params):
    # http_timeout is how long we wait for Telegram; a "timeout" in params is
    # Telegram's own long-poll wait (getUpdates). Both being called "timeout"
    # crashed every poll with "got multiple values for keyword argument".
    r = _session.post(f"{API}/bot{_token()}/{method}", json=params, timeout=http_timeout)
    data = r.json()
    if not data.get("ok"):
        raise RuntimeError(f"Telegram {method}: {data.get('description', r.status_code)}")
    return data["result"]


def send(chat_id, text):
    for i in range(0, max(1, len(text)), 4000):  # Telegram's limit is 4096 per message
        _call("sendMessage", chat_id=chat_id, text=text[i:i + 4000] or "…")


def notify(text) -> bool:
    """Send a message to every allowed Telegram user (e.g. a long brief that's
    too much to read aloud). False if the bot isn't set up."""
    ids = _allowed()
    if not _token() or not ids:
        return False
    for chat_id in ids:
        send(chat_id, text)
    return True


def send_file(path, caption="") -> bool:
    """Send a file (deck, document, picture...) to every allowed Telegram user. False if not set up."""
    ids = _allowed()
    if not _token() or not ids:
        return False
    for chat_id in ids:
        with open(path, "rb") as f:
            r = _session.post(f"{API}/bot{_token()}/sendDocument", data={"chat_id": chat_id, "caption": caption[:1000]},
                              files={"document": (os.path.basename(path), f)}, timeout=120)
        data = r.json()
        if not data.get("ok"):
            raise RuntimeError(f"Telegram sendDocument: {data.get('description', r.status_code)}")
    return True


def _download(file_id):
    path = _call("getFile", file_id=file_id)["file_path"]
    r = _session.get(f"{API}/file/bot{_token()}/{path}", timeout=30)
    r.raise_for_status()
    return r.content


def _photo_note(msg):
    """What a photo he sent shows, from the free vision model, as a note for the brain ('' if none).
    Lets him send a flyer, a receipt or a screenshot and say 'add this to my calendar'."""
    photos = msg.get("photo") or []
    doc = msg.get("document") or {}
    file_id = photos[-1]["file_id"] if photos else (
        doc.get("file_id") if str(doc.get("mime_type", "")).startswith("image/") else None)
    if not file_id:
        return ""
    import base64
    from brain import vision
    data = base64.b64encode(_download(file_id)).decode()
    ask = (msg.get("caption") or "").strip() or "What is this?"
    seen = vision.look(data, "Describe this photo for an assistant who can't see it: all text in it word for word "
                       "(dates, times, places, prices), then what it shows. He asks: " + ask,
                       "You read photos accurately and briefly.", str(doc.get("mime_type") or "image/jpeg"))
    return "[He sent a photo. It shows: " + (seen or "(no free vision model could read it)") + "]"


def _voice_to_text(file_id):
    path = _call("getFile", file_id=file_id)["file_path"]
    r = _session.get(f"{API}/file/bot{_token()}/{path}", timeout=30)
    r.raise_for_status()
    fd, tmp = tempfile.mkstemp(suffix=os.path.splitext(path)[1] or ".ogg")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(r.content)
        from audio.stt import transcribe
        return transcribe(_decode(tmp))
    finally:
        try:
            os.remove(tmp)
        except OSError as e:
            quiet("telegram", e)


def _decode(path):
    """Read a voice note into 16 kHz mono float32 samples for Whisper.
    We decode it ourselves because faster-whisper's own file reader passes
    a 'metadata_errors' option that newer PyAV versions no longer accept."""
    import av
    import numpy as np
    resampler = av.AudioResampler(format="s16", layout="mono", rate=16000)
    chunks = []
    with av.open(path) as container:
        for frame in container.decode(audio=0):
            frame.pts = None
            for out in resampler.resample(frame):
                chunks.append(out.to_ndarray().reshape(-1))
        for out in resampler.resample(None):  # flush what's left
            chunks.append(out.to_ndarray().reshape(-1))
    if not chunks:
        return np.zeros(0, dtype=np.float32)
    return np.concatenate(chunks).astype(np.float32) / 32768.0


# ---------- Approve / Deny buttons (skills/phone.py) ----------
_asks = {}            # id -> {"event", "answer", "messages": [(chat, message_id)]}
_ask_ids = iter(range(1, 10**9))


def ask(question: str, wait: float = 900):
    """Send question with Approve / Deny buttons to every allowed user; wait for a tap.
    True / False, or None if nobody answered in time (or the bot isn't set up)."""
    import threading
    ids = _allowed()
    if not _token() or not ids:
        return None
    n = next(_ask_ids)
    entry = _asks[n] = {"event": threading.Event(), "answer": None, "messages": []}
    buttons = {"inline_keyboard": [[{"text": "✅ Approve", "callback_data": f"ok:{n}"},
                                    {"text": "❌ Deny", "callback_data": f"no:{n}"}]]}
    for chat in ids:
        try:
            m = _call("sendMessage", chat_id=chat, text=question, reply_markup=buttons)
            entry["messages"].append((chat, m.get("message_id")))
        except Exception as e:
            print(f"[telegram] couldn't ask: {e}")
    if not entry["messages"]:
        _asks.pop(n, None)
        return None
    entry["event"].wait(wait)
    _asks.pop(n, None)
    if entry["answer"] is None:
        for chat, mid in entry["messages"]:
            try:
                _call("editMessageText", chat_id=chat, message_id=mid, text=question + "\n\n(No answer: I didn't do it.)")
            except Exception as e:
                quiet("telegram", e)
    return entry["answer"]


def handle_callback(cb):
    """A tap on Approve / Deny."""
    sender = (cb.get("from") or {}).get("id")
    data = str(cb.get("data") or "")
    kind, _, num = data.partition(":")
    entry = _asks.get(int(num)) if num.isdigit() else None
    ok = sender in _allowed() and entry is not None and kind in ("ok", "no")
    try:
        _call("answerCallbackQuery", callback_query_id=cb.get("id"),
              text=("Approved" if kind == "ok" else "Denied") if ok else "That question has expired.")
    except Exception as e:
        quiet("telegram", e)
    if not ok:
        return None
    entry["answer"] = kind == "ok"
    for chat, mid in entry["messages"]:
        try:
            _call("editMessageText", chat_id=chat, message_id=mid,
                  text=(cb.get("message") or {}).get("text", "") + ("\n\n✅ Approved" if kind == "ok" else "\n\n❌ Denied"))
        except Exception as e:
            quiet("telegram", e)
    entry["event"].set()
    return entry["answer"]


def _think(text):
    from brain import llm
    return " ".join(llm.think_stream(text, note=PHONE_NOTE, exclude_tools=PHONE_EXCLUDE, device="telegram")).strip()


def handle(update):
    """Answer one Telegram update. Returns the reply sent (or None)."""
    msg = update.get("message") or {}
    chat, sender = msg.get("chat", {}).get("id"), msg.get("from", {}).get("id")
    if chat is None or sender is None:
        return None
    allowed = _allowed()
    if sender not in allowed:
        if not allowed and msg.get("chat", {}).get("type") == "private":
            reply = (f"Hello. Your Telegram ID is {sender}. To let me answer you, add "
                     f"TELEGRAM_ALLOWED_IDS={sender} to the .env file on the PC and restart Hikari.")
            send(chat, reply)
            print(f"[telegram] message from {sender}, who isn't allowed yet (their ID was sent back)")
            return reply
        print(f"[telegram] ignored a message from {sender} (not in TELEGRAM_ALLOWED_IDS)")
        return None
    text = (msg.get("text") or "").strip()
    voice = msg.get("voice") or msg.get("audio")
    try:
        _call("sendChatAction", chat_id=chat, action="typing")
    except Exception as e:
        quiet("telegram", e)
    if not text and voice:
        try:
            text = _voice_to_text(voice["file_id"])
        except Exception as e:
            print(f"[telegram] voice note failed: {e}")
            send(chat, "Sorry, I couldn't make out that voice note.")
            return None
        if not text:
            send(chat, "I couldn't hear any words in that voice note.")
            return None
    if msg.get("photo") or msg.get("document"):
        try:
            note = _photo_note(msg)
        except Exception as e:
            print(f"[telegram] photo failed: {e}")
            note = ""
        if note:
            text = ((msg.get("caption") or "").strip() or "What's this?") + "\n" + note
    if not text:
        return None
    if text.startswith("/start"):
        reply = "Hikari here. Send me a message or a voice note."
        send(chat, reply)
        return reply
    from skills import self_suggest
    reply = self_suggest.handle_reply(text)  # "yes 2" / "no 1" to his weekly upgrade ideas
    if reply:
        send(chat, reply)
        return reply
    import lockin_link
    import ui_events
    hide = lockin_link.matches(text)  # Lock-in app phrases stay out of the log
    print(f"You (phone): {lockin_link.HIDDEN if hide else text}")
    ui_events.emit("you", f"(phone) {lockin_link.HIDDEN if hide else text}")
    try:
        reply = _think(text) or "Done."
    except Exception as e:
        print(f"[telegram] brain error: {e}")
        reply = "I'm having trouble reaching my servers, sir."
    print(f"HIKARI (phone): {lockin_link.HIDDEN if hide else reply}")
    send(chat, reply)
    return reply


def _wait_for_internet(sleep=time.sleep) -> bool:
    """While the internet is down, wait quietly (one line in the log when it
    goes and one when it's back). True if it had to wait."""
    if network.online():
        return False
    print("[telegram] offline: pausing the phone bot until the internet is back")
    while not network.online():
        sleep(OFFLINE_CHECK_SECONDS)
    print("[telegram] back online: phone bot running again")
    return True


def _offline_error(e: Exception) -> bool:
    """A failed poll that was really the internet going down."""
    if not (network.is_network_error(e) or isinstance(e, requests.Timeout)):
        return False
    return not network.recheck()


def _loop():
    offset = None
    failures = 0
    while True:
        if not getattr(config, "TELEGRAM_ON", True):  # turned off in Settings
            time.sleep(5)
            continue
        if _wait_for_internet():
            failures = 0
        try:
            params = {"timeout": 30, "allowed_updates": ["message", "callback_query"]}
            if offset is not None:
                params["offset"] = offset
            updates = _call("getUpdates", http_timeout=40, **params)
            failures = 0
            for u in updates:
                offset = u["update_id"] + 1
                try:
                    if u.get("callback_query"):
                        handle_callback(u["callback_query"])
                    else:
                        handle(u)
                except Exception as e:
                    print(f"[telegram] couldn't answer a message: {e}")
        except Exception as e:
            if _offline_error(e):
                continue  # _wait_for_internet() takes it from here, quietly
            if "Conflict" in str(e):
                # The room hub polled the same bot (it thinks the PC is off). The hub backs off on its own;
                # say so once an hour, not every two minutes.
                if time.time() - _conflict_said[0] > 3600:
                    _conflict_said[0] = time.time()
                    print("[telegram] another copy (probably the room hub) is reading the bot too; "
                          "the PC keeps it, the hub backs off")
                time.sleep(1)
                continue
            failures += 1
            if failures in (1, 10) or failures % 100 == 0:
                print(f"[telegram] connection problem ({e}); retrying")
            time.sleep(min(60, 2 * failures))


_thread = None
_conflict_said = [0.0]


def start():
    """Run the bot in the background if a token is set (and it's on in Settings)."""
    global _thread
    if not _token() or not getattr(config, "TELEGRAM_ON", True):
        return False
    if _thread and _thread.is_alive():
        return True
    if not _allowed():
        print("[telegram] bot on, but TELEGRAM_ALLOWED_IDS is empty: message the bot to get your ID")
    _thread = threading.Thread(target=_loop, daemon=True, name="telegram")
    _thread.start()
    print("[telegram] phone bot running")
    return True
