"""The PC side of the room hub (the Jetson Nano speaker, hub/nano_hub.py).

The hub hears "Hey Hikari", turns speech into text and asks the PC Hikari
here when the PC is on. When the PC is off it answers on its own with the
free brains.

  UDP  HUB_PORT+1  the hub broadcasts "JARVIS_HUB?" and we answer "JARVIS_PC <port>"
  HTTP HUB_PORT    POST /pair   first hub to ask gets a token (and the free API
                                keys, so it can answer while the PC is off)
                   GET  /ping   is the PC up?
                   POST /ask    {"text": "..."} -> {"reply": "..."}   (needs the token)

Wake claim: when the PC hears its wake word it POSTs /pc-alive {"woke": true} at once, and
the hub stays quiet for that wake (both mics hear him at the desk).
Heartbeat: every 15 s we POST /pc-alive to the hub's phone API (port 47332) with the
token, so the hub knows the PC is on even if Windows' firewall drops its pings, and
follows the PC to a new address. The hub's address is learned from its requests (or
set HUB_ADDRESS in keys/env).

Only addresses on the home network are answered. The paired hub is saved in
memory/room_hub.json; delete that file to pair a new one. Windows asks once
whether Python may use the network: choose Allow (private networks)."""
import ipaddress
import json
import os
import secrets
import socket
import threading
import http.server
import time
import urllib.request

import config

HUB_NOTE = ("[Said out loud to the room hub, the speaker in his room (not at the PC). Your reply is spoken there: "
            "keep it short. Anything on the PC screen may be out of his sight.]\n")
HUB_EXCLUDE = ("shut_down",)  # "turn off" in the room shouldn't switch the PC Hikari off
# What the hub needs when the PC is off (brains, Govee light, calendar, Gmail, Telegram): never the paid Claude key.
FREE_KEYS = ("GROQ_API_KEY", "CEREBRAS_API_KEY", "GEMINI_API_KEY", "MISTRAL_API_KEY", "GITHUB_MODELS_TOKEN",
             "OPENROUTER_API_KEY", "GOVEE_API_KEY", "GMAIL_ADDRESS", "GMAIL_APP_PASSWORD", "CALENDAR_ICS_URLS",
             "CANVAS_CALENDAR_FEED", "ICLOUD_USERNAME", "ICLOUD_APP_PASSWORD", "ICLOUD_CALENDAR",
             "TELEGRAM_BOT_TOKEN", "TELEGRAM_ALLOWED_IDS", "COHERE_API_KEY", "NVIDIA_API_KEY",
             "ZAI_API_KEY", "HUB_GITHUB_TOKEN", "SAMBANOVA_API_KEY", "CLOUDFLARE_API_TOKEN",
             "CLOUDFLARE_ACCOUNT_ID", "HOME_ADDRESS", "SCHOOL_ADDRESS", "WORK_ADDRESS", "PLACES", "TRAVEL_MODE",
             "TRAVEL_BLOCKS", "SCHEDULE_HOURS", "SCHEDULE_WEEKEND_HOURS", "SCHEDULE_BUFFER_MIN", "SCHEDULE_PRAYERS")
MAX_BODY = 20_000
MIND_BODY = 4_000_000  # /mind/sync carries a batch of notes, /stt a clip of speech
HEARTBEAT_EVERY = 15
HEALTH_EVERY = 600  # s: ask the hub for its self-check (hub/health.py), logged as [hub health]
HUB_PHONE_PORT = 47332
_server = None
_lock = threading.Lock()


def port() -> int:
    return int(getattr(config, "HUB_PORT", 47330))


def _path():
    return os.path.join(config.MEMORY_DIR, "room_hub.json")


def _load() -> dict:
    try:
        with open(_path(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _save(data: dict):
    os.makedirs(config.MEMORY_DIR, exist_ok=True)
    with open(_path(), "w", encoding="utf-8") as f:
        json.dump(data, f)


def is_home_address(ip: str) -> bool:
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return a.is_private or a.is_loopback or a.is_link_local


def free_keys() -> dict:
    out = {}
    for k in FREE_KEYS:
        v = getattr(config, k, None)
        if v:
            out[k] = " ".join(v) if isinstance(v, (list, tuple)) else str(v)
    return out


def facts() -> list:
    """What Hikari knows about Ziad, so the hub can use it while the PC is off."""
    try:
        from brain import memory
        return memory.load_facts()[-300:]
    except Exception:
        return []


def lessons() -> list:
    """What his corrections taught PC Hikari ("he means Apple Music"), so the hub follows them too."""
    try:
        from brain import lessons as _lessons
        return [x["lesson"] for x in _lessons.load()][-60:]
    except Exception:
        return []


def pair(hub_id: str, name: str = "") -> dict:
    """Pair a hub: the first one is trusted; after that only the same hub gets its token back."""
    hub_id = str(hub_id or "")[:100]
    if not hub_id:
        return {}
    with _lock:
        saved = _load()
        if saved.get("id") and saved["id"] != hub_id:
            return {}
        if not saved.get("token"):
            saved = {"id": hub_id, "name": str(name)[:60], "token": secrets.token_urlsafe(24)}
            _save(saved)
            print(f"[hub] paired with the room hub '{saved['name'] or hub_id}'")
    return {"token": saved["token"], "keys": free_keys(), "facts": facts(), "lessons": lessons()}


def remember_hub(ip: str):
    """Keep the paired hub's address (from its requests) so the heartbeat knows where to go."""
    with _lock:
        saved = _load()
        if saved.get("token") and ip and saved.get("hub") != ip:
            saved["hub"] = ip
            _save(saved)


def hub_address() -> str:
    return os.getenv("HUB_ADDRESS") or str(getattr(config, "HUB_ADDRESS", "") or "") or _load().get("hub", "")


_news: list = []          # short lines for the hub's activity log ("update me"), sent with the next heartbeat
_news_lock = threading.Lock()


def push_news(text: str):
    """Something the PC did on its own (a self-upgrade): the hub adds it to its activity log."""
    with _news_lock:
        _news.append(str(text)[:300])
        del _news[:-10]


_health_seen: dict = {}


def log_health(h: dict):
    """Log the hub's self-check: the whole thing to memory/hub_health.json, and only the
    parts that changed to jarvis.log as [hub health] lines (so a log review sees mic, Whisper
    and power trouble on the hub without SSH)."""
    if not isinstance(h, dict):
        return
    try:
        with open(os.path.join(config.MEMORY_DIR, "hub_health.json"), "w", encoding="utf-8") as f:
            json.dump(dict(h, at=time.strftime("%Y-%m-%d %H:%M:%S")), f, indent=1)
    except OSError:
        pass
    for key in ("power", "temps", "mics", "power_events", "hearing", "error"):
        if key in h and h[key] != _health_seen.get(key):
            _health_seen[key] = h[key]
            val = h[key]
            if key == "hearing" and isinstance(val, list):
                val = " | ".join(val[-6:])
            print(f"[hub health] {key}: {json.dumps(val, ensure_ascii=False)[:600] if not isinstance(val, str) else val[:600]}")
    if h.get("power_events") and not all("oc alarm" in str(e).lower() for e in h["power_events"]):
        print("[hub health] power warning: the hub's kernel logged under-voltage/over-current/throttling "
              "in the last day; check its power supply (5 V 4 A barrel + J48 jumper)")


def heartbeat_once(woke: bool = False, health: bool = False) -> bool:
    """Tell the hub we're on. True if it heard us. woke=True: we just heard the wake word.
    health=True: also ask for the hub's self-check and log it (log_health)."""
    saved, hub = _load(), hub_address()
    if not (saved.get("token") and hub):
        return False
    body = {"port": port(), "woke": True} if woke else {"port": port()}
    if health:
        body["health"] = True
    with _news_lock:
        news = list(_news)
    if news:
        body["news"] = news
    req = urllib.request.Request(f"http://{hub}:{HUB_PHONE_PORT}/pc-alive", data=json.dumps(body).encode(),
                                 headers={"X-Hub-Token": saved["token"], "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20 if health else 3) as r:
            if r.status == 200 and news:
                with _news_lock:
                    del _news[:len(news)]
            if r.status == 200 and health:
                try:
                    log_health(json.loads(r.read(200_000) or b"{}").get("health"))
                except ValueError:
                    pass
            return r.status == 200
    except (OSError, ValueError):
        return False


def claim_wake():
    """We heard "Hikari" at the PC: tell the room hub so it doesn't answer the same wake too
    (he's at the desk, both mics hear him). In the background; never slows the wake."""
    if _server is None:
        return
    threading.Thread(target=heartbeat_once, kwargs={"woke": True}, daemon=True, name="hub-claim").start()


LOCKIN_EVERY = 600  # seconds: the Lock-in app's goal names and prayer times (lockin_link.py)


def _heartbeat():
    import lockin_link
    was, last_health, last_lockin = None, 0.0, 0.0
    while True:
        want = time.time() - last_health >= HEALTH_EVERY
        ok = heartbeat_once(health=want)
        if ok and want:
            last_health = time.time()
        if ok and time.time() - last_lockin >= LOCKIN_EVERY:
            lockin_link.refresh()
            last_lockin = time.time()
        if ok != was and hub_address():
            print(f"[hub] heartbeat to the room hub at {hub_address()}: " + ("ok" if ok else "no answer"))
            was = ok
        time.sleep(HEARTBEAT_EVERY)


def hub_snapshot(timeout: float = 8.0):
    """One webcam picture (JPEG bytes) from the room hub's camera, or None (no hub, no camera, camera off)."""
    saved, hub = _load(), hub_address()
    if not (hub and saved.get("token")):
        return None
    req = urllib.request.Request(f"http://{hub}:{HUB_PHONE_PORT}/camera/snap",
                                 headers={"X-Hub-Token": saved["token"]})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = r.read(5_000_000)
            return data if r.status == 200 and data[:2] == b"\xff\xd8" else None
    except Exception as e:
        print(f"[hub] no camera picture from the room hub: {e}")
        return None


def hub_camera(text: str, timeout: float = 45.0):
    """A camera sentence ("camera health", "scan this page") done by the room hub's webcam. The reply, or None."""
    saved, hub = _load(), hub_address()
    if not (hub and saved.get("token")):
        return None
    req = urllib.request.Request(f"http://{hub}:{HUB_PHONE_PORT}/camera/do", data=json.dumps({"text": text}).encode(),
                                 headers={"X-Hub-Token": saved["token"], "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read(100_000) or b"{}").get("reply")
    except Exception as e:
        print(f"[hub] the room hub's camera didn't answer: {e}")
        return None


def projector(tool: str, args: dict, timeout: float = 15.0):
    """Run a projector / desk-mode tool on the room hub (the projector is plugged in there). The reply, or None."""
    saved, hub = _load(), hub_address()
    if not (hub and saved.get("token")):
        return None
    req = urllib.request.Request(f"http://{hub}:{HUB_PHONE_PORT}/projector",
                                 data=json.dumps({"tool": tool, "args": args or {}}).encode(),
                                 headers={"X-Hub-Token": saved["token"], "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read(100_000) or b"{}").get("reply")
    except Exception as e:
        print(f"[hub] projector {tool} on the room hub failed: {e}")
        return None


def token_ok(token: str) -> bool:
    saved = _load().get("token")
    return bool(saved and token and secrets.compare_digest(str(saved), str(token)))


def ask(text: str) -> str:
    from brain import llm
    import lockin_link
    hide = lockin_link.matches(text)  # Lock-in app phrases stay out of the log
    print(f"You (room hub): {lockin_link.HIDDEN if hide else text}")
    try:
        import ui_events
        ui_events.emit("you", f"(room) {lockin_link.HIDDEN if hide else text}")
    except Exception as exc:
        print("[room] couldn't show the room message ({}: {})".format(type(exc).__name__, exc))
    reply = " ".join(llm.think_stream(text, note=HUB_NOTE, exclude_tools=HUB_EXCLUDE, device="hub")).strip()
    print(f"Hikari (room hub): {lockin_link.HIDDEN if hide else reply}")
    return reply


def hear(data: dict) -> dict:
    """A clip from the room hub read by this PC's GPU (audio/gpu_stt.py). {"text": None} when it can't, or when
    it's Arabic, so the hub asks the cloud; "ready" says whether to try again for the next clip."""
    import base64
    import io
    import wave

    import numpy as np
    from audio import gpu_stt
    if not gpu_stt.ready():
        return {"text": None, "ready": False}
    with wave.open(io.BytesIO(base64.b64decode(data.get("wav") or "")), "rb") as w:
        if (w.getframerate(), w.getnchannels(), w.getsampwidth()) != (16000, 1, 2):
            raise ValueError("need 16 kHz mono 16-bit")
        audio = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    spot = bool(data.get("spot"))   # a short word that may be his name: any language will do
    got = gpu_stt.hear(audio, "" if spot else str(data.get("hint") or "")[:600], wait=3.0)
    if got is None:
        return {"text": None, "ready": False}
    return {"text": got.text if got.sure or spot else None, "ready": True}


class _Handler(http.server.BaseHTTPRequestHandler):
    def _send(self, obj, code=200):
        data = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _home(self) -> bool:
        if is_home_address(self.client_address[0]):
            return True
        self.send_error(403)
        return False

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        big = self.path.startswith(("/mind/", "/stt")) and token_ok(self.headers.get("X-Hub-Token", ""))
        if n > (MIND_BODY if big else MAX_BODY):
            return None
        try:
            return json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return None

    def do_GET(self):
        if not self._home():
            return
        if self.path.partition("?")[0] == "/ping":
            return self._send({"jarvis": True})
        self.send_error(404)

    def do_POST(self):
        if not self._home():
            return
        data = self._body()
        if not isinstance(data, dict):
            return self.send_error(400)
        path = self.path.partition("?")[0]
        if path == "/pair":
            got = pair(data.get("id"), data.get("name", ""))
            if got:
                remember_hub(self.client_address[0])
            return self._send(got) if got else self._send({"error": "another hub is paired"}, 403)
        if not token_ok(self.headers.get("X-Hub-Token", "")):
            return self._send({"error": "not paired"}, 401)
        remember_hub(self.client_address[0])
        if path == "/keys":
            return self._send({"keys": free_keys(), "facts": facts(), "lessons": lessons()})
        if path == "/stt":  # the hub heard something: this PC's GPU reads it
            try:
                return self._send(hear(data))
            except Exception as e:
                print(f"[hub] couldn't read the hub's clip: {type(e).__name__}: {e}")
                return self._send({"text": None, "ready": False}, 400)
        if path == "/mind/sync":  # the hub's mind and the PC's swap changed notes (newer wins)
            from skills import mind_tools
            return self._send(mind_tools.get().serve_sync(data))
        if path == "/stats":  # the hub's Stats page shows PC requests too
            import stats_log
            from brain import usage
            return self._send({"entries": stats_log.load(usage.requests_path(), 30)})
        if path == "/update":  # he said "update yourself" to the room hub: this PC updates too
            import updater
            note = updater.update_now()
            print(f"[hub] update from the room hub: {note}")
            updated = not note.startswith("Already")
            if updated:  # he asked for it: restart onto the new version now (as the idle update does)
                threading.Timer(10, updater.restart).start()
            return self._send({"updated": updated, "note": note})
        if path == "/ask":
            text = str(data.get("text", "")).strip()[:2000]
            if not text:
                return self._send({"reply": ""})
            try:
                from audio import echo
                if echo.is_echo(text):
                    # The hub's mic heard the PC saying something ("I've updated myself to v...") as his words.
                    print(f"[hub] ignored (Hikari's own voice from the PC speaker): {text}")
                    return self._send({"reply": "", "ignored": True})
                return self._send({"reply": ask(text) or "Done."})
            except Exception as e:
                print(f"[hub] couldn't answer the room hub: {type(e).__name__}: {e}")
                return self._send({"error": str(e)[:200]}, 500)
        self.send_error(404)

    def log_message(self, *a):
        pass


def _discovery():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        s.bind(("", port() + 1))
    except OSError as e:
        print(f"[hub] couldn't listen for the room hub on UDP {port() + 1}: {e}")
        return
    while True:
        try:
            data, addr = s.recvfrom(256)
            if data.strip() == b"JARVIS_HUB?" and is_home_address(addr[0]):
                s.sendto(f"JARVIS_PC {port()}".encode(), addr)
                remember_hub(addr[0])  # the hub looking for us: now the heartbeat knows where it is
        except OSError:
            pass


def start():
    """Listen for the room hub on the home network."""
    global _server
    if _server is not None or not getattr(config, "ROOM_HUB", True):
        return
    try:
        _server = http.server.ThreadingHTTPServer(("0.0.0.0", port()), _Handler)
    except OSError as e:
        print(f"[hub] couldn't listen on port {port()} for the room hub: {e}")
        return
    threading.Thread(target=_server.serve_forever, daemon=True, name="room-hub").start()
    threading.Thread(target=_discovery, daemon=True, name="room-hub-find").start()
    threading.Thread(target=_heartbeat, daemon=True, name="room-hub-heartbeat").start()
    print(f"[hub] listening for the room hub on port {port()}"
          + (" (paired)" if _load().get("token") else " (not paired yet)"))
