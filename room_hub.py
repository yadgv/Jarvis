"""The PC side of the room hub (the Jetson Nano speaker, hub/nano_hub.py).

The hub hears "Hey Hikari", turns speech into text and asks the PC Hikari
here when the PC is on. When the PC is off it answers on its own with the
free brains.

  UDP  HUB_PORT+1  the hub broadcasts "JARVIS_HUB?" and we answer "JARVIS_PC <port>"
  HTTP HUB_PORT    POST /pair   first hub to ask gets a token (and the free API
                                keys, so it can answer while the PC is off)
                   GET  /ping   is the PC up?
                   POST /ask    {"text": "..."} -> {"reply": "..."}   (needs the token)

Only addresses on the home network are answered. The paired hub is saved in
memory/room_hub.json; delete that file to pair a new one. Windows asks once
whether Python may use the network: choose Allow (private networks)."""
import ipaddress
import json
import os
import re
import secrets
import socket
import threading
import http.server

import config

HUB_NOTE = ("[Said out loud to the room hub, the speaker in his room (not at the PC). Your reply is spoken there: "
            "keep it short. Anything on the PC screen may be out of his sight.]\n")
HUB_EXCLUDE = ("shut_down",)  # "turn off" in the room shouldn't switch the PC Hikari off
# What the hub needs when the PC is off (brains, Govee light, calendar, Gmail, Telegram): never the paid Claude key.
FREE_KEYS = ("GROQ_API_KEY", "CEREBRAS_API_KEY", "GEMINI_API_KEY", "MISTRAL_API_KEY", "GITHUB_MODELS_TOKEN",
             "OPENROUTER_API_KEY", "GOVEE_API_KEY", "GMAIL_ADDRESS", "GMAIL_APP_PASSWORD", "CALENDAR_ICS_URLS",
             "CANVAS_CALENDAR_FEED", "ICLOUD_USERNAME", "ICLOUD_APP_PASSWORD",
             "TELEGRAM_BOT_TOKEN", "TELEGRAM_ALLOWED_IDS")
MAX_BODY = 20_000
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
    return {"token": saved["token"], "keys": free_keys(), "facts": facts()}


IDEAS_NOTE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Hikari", "00 Inbox", "Suggestions.md")
IDEAS_HEAD = ("---\ntype: note\ntags: [inbox, ideas]\nsummary: \"Hikari's own weekly ideas for improving "
              "itself (from the room hub). Tick what to build; agents read this.\"\n---\n# Suggestions\n\n"
              "Written by the room hub every Sunday (hub/hub_tasks.py IdeaBox). Tick [x] the ones to build.\n")


def save_ideas(text: str, path: str = "") -> bool:
    """Add the hub's ideas to the vault's Suggestions note."""
    path = path or IDEAS_NOTE
    lines = [re.sub(r"^\s*[-*]\s+(?:\[.\]\s*)?", "- [ ] ", ln) for ln in text.strip().splitlines()]
    if not any(ln.startswith("- [ ]") for ln in lines):
        return False
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        new = not os.path.exists(path)
        with open(path, "a", encoding="utf-8") as f:
            f.write((IDEAS_HEAD if new else "") + "\n" + "\n".join(lines) + "\n")
        print("[hub] saved Hikari's ideas for itself to the vault (Suggestions)")
        return True
    except OSError as e:
        print(f"[hub] couldn't save ideas: {e}")
        return False


def token_ok(token: str) -> bool:
    saved = _load().get("token")
    return bool(saved and token and secrets.compare_digest(str(saved), str(token)))


def ask(text: str) -> str:
    from brain import llm
    print(f"You (room hub): {text}")
    try:
        import ui_events
        ui_events.emit("you", f"(room) {text}")
    except Exception:
        pass
    reply = " ".join(llm.think_stream(text, note=HUB_NOTE, exclude_tools=HUB_EXCLUDE, device="hub")).strip()
    print(f"Hikari (room hub): {reply}")
    return reply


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
        if n > MAX_BODY:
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
            return self._send(got) if got else self._send({"error": "another hub is paired"}, 403)
        if not token_ok(self.headers.get("X-Hub-Token", "")):
            return self._send({"error": "not paired"}, 401)
        if path == "/keys":
            return self._send({"keys": free_keys(), "facts": facts()})
        if path == "/stats":  # the hub's Stats page shows PC requests too
            import stats_log
            from brain import usage
            return self._send({"entries": stats_log.load(usage.requests_path(), 30)})
        if path == "/ideas":  # the hub's weekly ideas for improving Hikari -> the vault
            return self._send({"ok": save_ideas(str(data.get("text", ""))[:MAX_BODY])})
        if path == "/ask":
            text = str(data.get("text", "")).strip()[:2000]
            if not text:
                return self._send({"reply": ""})
            try:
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
    print(f"[hub] listening for the room hub on port {port()}"
          + (" (paired)" if _load().get("token") else " (not paired yet)"))
