"""Talk to Hikari from the iPhone (Siri Shortcut or home-screen web app).

The room hub is always on, so the phone talks to it. The hub answers what it can
(lights, music, routines, timers) and hands the rest to PC Hikari when the PC is up,
else to the free brains: the same path as talking to it in the room.

  GET  /                  home-screen web app (index.html)
  GET  /manifest.json     web app manifest
  GET  /icon.svg          home-screen icon
  GET  /ping              {"hikari": true}
  POST /ask {"text": ..}  {"reply": ..}   header: Authorization: Bearer <PHONE_TOKEN>
  GET /stats              usage numbers for /stats.html (same header)
  POST /pc-alive          PC Hikari's heartbeat every 15 s (header X-Hub-Token: the pairing token);
                          {"health": true} adds the hub self-check (hub/health.py) to the reply;
                          {"woke": true} = PC Hikari just heard its wake word, so the hub stays quiet
  GET /history            chat history for /history.html: ?days=N&q=search&format=json|txt (txt = download)
  GET /live               right-now hub status for /stats.html (same header; cheap, polled every 3 s)
  GET /camera/live.jpg    live preview frame for /camera.html (phone token; only while 'camera preview' is on)
  POST /camera/preview {"on": bool, ...}  the camera page's switches (phone token): on (preview), overlay, gesture,
                          watch, sensitivity, camera (on/off), reset
  GET /camera/stats       camera page numbers: fps, size, device, backend, people/hand, counts, CPU/RAM (phone token)
  GET /camera/photo       one full webcam picture for the phone app's Photo button (phone token); not kept on the hub
  POST /camera/ask {"q": ..}  a picture now, read by a free vision model (hub/hub_vision.py); {"reply": ..}
  GET /camera/snap        one webcam JPEG for PC Hikari (header X-Hub-Token: the pairing token); never saved
  GET /camera/health      camera health checks (light, focus, frames, GPU, errors) + wave-2 counts (camera_kit; routes=)
  GET/POST /camera/kit    wave-2 switches + gesture map; POST {"set": {..}} / {"gesture", "action"} / {"say": ".."}
  GET /camera/hand        index fingertip {x, y, pinch, gesture, age} 0..1 for the desk projector ("hand tracking" on)
  GET /agency             Actions panel: autonomy level, emails waiting to go out, what he did lately (phone token)
  POST /agency {"do": "cancel"|"send"|"undo", "id": ..} or {"level": 0-2}  approve/deny from the app (phone token)
  GET/POST /scenes       his scenes: list, {"run": name}, {"save": {...}}, {"delete": name} (hub/scenes.py; phone token)
  GET /widget             tiny status for a Home Screen widget (Scriptable) or a Shortcut (phone token)
  (routes=)               more phone-token routes, {"GET /x": fn(query) -> dict, "POST /x": fn(body) -> dict}
                          "PC POST /x": fn(pairing_token, body) -> dict (None = not paired), for PC Hikari
  GET /lockin/            the Lock-in app (phone_web/lockin/); POST /lockin/sync = its small copy of today (hub/lockin.py)
  POST /projector         PC Hikari forwarding a projector/desk tool when PROJECTOR_ON_HUB (pairing token)
  POST /presence {"state": "home"|"away"}  from the iPhone's arrive/leave-home Shortcut automations
                          (same header); {"ok": true, "state": ..}

Only home-network and Tailscale (100.64.0.0/10) addresses get in, and every /ask needs
the token. The token is PHONE_TOKEN in keys.env, or one made on first start and saved
in ~/.jarvis-hub/phone_token (printed in the log). Runs on Python 3.8 (the Nano)."""
import hmac
import http.server
import ipaddress
import json
import os
import re
import secrets
import socketserver
import threading
import time
import sys
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chat_log  # noqa: E402  (chat history, /history)

PORT = 47332
# Split hub (nano_hub.py HUB_ROLE): the camera Nano passes every request but these to the AI Nano over the
# cable; PROXY["to"]() is the AI Nano's base URL or None. PEERS: addresses whose X-Hikari-From is believed.
LOCAL_PATHS = ("/camera", "/projector", "/peer")
PROXY = {"to": None, "down_until": 0.0}
PEERS = set()
MAX_BODY = 16 * 1024
TAILSCALE = ipaddress.ip_network("100.64.0.0/10")
WEB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "phone_web")
_STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/manifest.json": ("manifest.json", "application/manifest+json; charset=utf-8"),
    "/icon.svg": ("icon.svg", "image/svg+xml"),
    "/icon-180.png": ("icon-180.png", "image/png"),
    "/icon-512.png": ("icon-512.png", "image/png"),
    "/stats.html": ("stats.html", "text/html; charset=utf-8"),
    "/orb.js": ("orb.js", "text/javascript; charset=utf-8"),
    "/history.html": ("history.html", "text/html; charset=utf-8"),
    "/camera.html": ("camera.html", "text/html; charset=utf-8"),
    "/app.css": ("app.css", "text/css; charset=utf-8"),
    "/sw.js": ("sw.js", "text/javascript; charset=utf-8"),
    "/tabs.js": ("tabs.js", "text/javascript; charset=utf-8"),
    "/hikari-widget.js": ("hikari-widget.js", "text/plain; charset=utf-8"),
}
_KINDS = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
          ".png": "image/png", ".woff2": "font/woff2", ".webmanifest": "application/manifest+json; charset=utf-8"}


def _add_lockin():
    """The Lock-in app (phone_web/lockin/, copied from its own project) at /lockin/: only the files that are there."""
    top = os.path.join(WEB_DIR, "lockin")
    for folder, _, names in os.walk(top):
        for name in names:
            kind = _KINDS.get(os.path.splitext(name)[1])
            if kind:
                rel = os.path.relpath(os.path.join(folder, name), WEB_DIR).replace(os.sep, "/")
                _STATIC["/" + rel] = (rel, kind)
    if "/lockin/index.html" in _STATIC:
        _STATIC["/lockin/"] = _STATIC["/lockin/index.html"]


_add_lockin()


def allowed_address(ip):
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return a.is_private or a.is_loopback or a in TAILSCALE


def load_token(keys, path):
    """PHONE_TOKEN from keys.env, else the saved one, else a new one (saved)."""
    tok = str(keys.get("PHONE_TOKEN") or "").strip()
    if tok:
        return tok
    try:
        with open(path) as f:
            tok = f.read().strip()
    except OSError:
        tok = ""
    if not tok:
        tok = secrets.token_urlsafe(18)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(tok)
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
    return tok


def make_handler(token, answer, log, stats=None, live=None, pc_alive=None, presence=None, history=None,
                 camera=None, camera_live=None, camera_preview=None, camera_stats=None, health=None,
                 agency=None, camera_photo=None, camera_ask=None, routes=None, private=None):
    routes = dict(routes or {})

    class Handler(http.server.BaseHTTPRequestHandler):
        def _send(self, obj, code=200):
            data = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _send_file(self, filename, content_type):
            try:
                with open(os.path.join(WEB_DIR, filename), "rb") as f:
                    data = f.read()
            except OSError:
                return self.send_error(404)
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(data)

        def _write(self, data):
            """Send bytes; the phone closing the page mid-picture (broken pipe) is normal, not an error."""
            try:
                self.wfile.write(data)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass

        def _ok(self):
            if not allowed_address(self.client_address[0]):
                self.send_error(403)
                return False
            return True

        def _ip(self):
            """The asker's address (the phone's or PC's, also when the camera Nano passed it on)."""
            ip = self.client_address[0]
            return (self.headers.get("X-Hikari-From") or ip) if ip in PEERS else ip

        def _proxied(self, path):
            """Camera Nano: hand the request to the AI Nano and relay its answer. False = do it here
            (a camera path, or the AI Nano is down: then this Nano answers like the old single hub)."""
            to = PROXY["to"] and PROXY["to"]()
            if not to or path.startswith(LOCAL_PATHS) or time.time() < PROXY["down_until"]:
                return False
            n = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(n) if 0 < n <= 8 * 1024 * 1024 else None
            if body is not None:
                import io
                self.rfile = io.BytesIO(body)  # still readable if we end up answering here
            headers = {k: v for k, v in self.headers.items() if k.lower() not in ("host", "connection")}
            headers["X-Hikari-From"] = self._ip()
            req = urllib.request.Request(to + self.path, data=body, headers=headers, method=self.command)
            try:
                r = urllib.request.urlopen(req, timeout=120)
            except urllib.error.HTTPError as e:
                r = e  # the AI Nano's own 401/404: pass it on
            except (OSError, ValueError) as e:
                PROXY["down_until"] = time.time() + 30
                log("AI Nano not answering ({}); answering here".format(type(e).__name__))
                return False
            data = r.read()
            self.send_response(r.status if hasattr(r, "status") else r.code)
            for k in ("Content-Type", "Cache-Control", "Content-Disposition"):
                if r.headers.get(k):
                    self.send_header(k, r.headers[k])
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self._write(data)
            return True

        def _authorized(self):
            got = self.headers.get("Authorization", "").replace("Bearer", "", 1).strip()
            return bool(got) and hmac.compare_digest(got, token)

        def _route(self, key, arg):
            """One of the extra phone-token routes (scenes, widget, push...)."""
            if not self._authorized():
                return self._send({"error": "wrong token"}, 401)
            try:
                out = routes[key](arg)
            except Exception as e:
                log("{} failed: {}: {}".format(key, type(e).__name__, e))
                return self._send({"error": "{} failed".format(key.split(" ", 1)[1])}, 500)
            return self._send(out if isinstance(out, dict) else {"reply": out},
                              400 if isinstance(out, dict) and out.get("error") else 200)

        def do_GET(self):
            if not self._ok():
                return
            path = self.path.partition("?")[0]
            if path == "/lockin":  # before the hand-over: that would follow the redirect and lose the "/"
                self.send_response(301)
                self.send_header("Location", "/lockin/")
                self.send_header("Content-Length", "0")
                return self.end_headers()
            if self._proxied(path):
                return
            if path == "/ping":
                return self._send({"hikari": True})
            if "GET " + path in routes:
                qs = urllib.parse.parse_qs(self.path.partition("?")[2])
                return self._route("GET " + path, {k: v[0] for k, v in qs.items()})
            if path == "/camera/stats":  # the camera page's numbers and switches (phone token)
                if not self._authorized():
                    return self._send({"error": "wrong token"}, 401)
                if not camera_stats:
                    return self._send({"error": "no camera on the hub"}, 404)
                try:
                    return self._send(camera_stats())
                except Exception as e:
                    return self._send({"error": "{}: {}".format(type(e).__name__, e)}, 500)
            if path == "/camera/live.jpg":  # the live preview (phone token; only while he turned the preview on)
                if not self._authorized():
                    return self._send({"error": "wrong token"}, 401)
                try:
                    pic = camera_live() if camera_live else None
                except Exception as e:  # say it on the camera page instead of a dead request
                    log("camera preview failed: {}: {}".format(type(e).__name__, e))
                    pic = "Camera error: {}: {}".format(type(e).__name__, e)
                if not pic or not isinstance(pic, bytes):  # a sentence: why there's no picture
                    return self._send({"error": pic if isinstance(pic, str) and pic else
                                       "No picture. Say 'camera check' to the hub."}, 403)
                self.send_response(200)
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(pic)))
                self.end_headers()
                return self._write(pic)
            if path == "/camera/photo":  # the app's Photo button (phone token); never saved on the hub
                if not self._authorized():
                    return self._send({"error": "wrong token"}, 401)
                try:
                    pic = camera_photo() if camera_photo else "No camera on the hub."
                except Exception as e:
                    log("camera photo failed: {}: {}".format(type(e).__name__, e))
                    pic = "Camera error: {}: {}".format(type(e).__name__, e)
                if not isinstance(pic, bytes) or not pic:
                    return self._send({"error": pic if isinstance(pic, str) and pic else "No picture."}, 403)
                self.send_response(200)
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(pic)))
                self.end_headers()
                return self._write(pic)
            if path == "/camera/snap":  # PC Hikari asking for one webcam picture (its pairing token); never saved
                pic = camera(self.headers.get("X-Hub-Token", "")) if camera else None
                if not pic:
                    return self._send({"error": "no picture"}, 404)
                self.send_response(200)
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(pic)))
                self.end_headers()
                return self._write(pic)
            if path == "/live":  # right-now status for stats.html, polled every few seconds
                if not self._authorized():
                    return self._send({"error": "wrong token"}, 401)
                try:
                    return self._send(live() if live else {})
                except Exception as e:
                    log("live failed: {}: {}".format(type(e).__name__, e))
                    return self._send({"error": "live failed"}, 500)
            if path == "/agency":  # the Actions panel (phone token)
                if not self._authorized():
                    return self._send({"error": "wrong token"}, 401)
                if not agency:
                    return self._send({"error": "no autonomy on this hub"}, 404)
                try:
                    return self._send(agency.phone_view())
                except Exception as e:
                    log("agency view failed: {}: {}".format(type(e).__name__, e))
                    return self._send({"error": "agency failed"}, 500)
            if path == "/stats":  # numbers for stats.html (same token as /ask)
                if not self._authorized():
                    return self._send({"error": "wrong token"}, 401)
                try:
                    q = self.path.partition("?")[2]
                    m = re.search(r"(?:^|&)days=(\d+)", q)
                    days = min(max(int(m.group(1)), 1), 30) if m else 7
                    return self._send(stats(days) if stats else {})
                except Exception as e:
                    log("stats failed: {}: {}".format(type(e).__name__, e))
                    return self._send({"error": "stats failed"}, 500)
            if path == "/history":  # chat history: ?days=N&q=text&format=json|txt (txt = download)
                if not self._authorized():
                    return self._send({"error": "wrong token"}, 401)
                try:
                    qs = urllib.parse.parse_qs(self.path.partition("?")[2])
                    days = min(max(int((qs.get("days") or ["7"])[0] or 7), 1), 3650)
                    turns = history(days, (qs.get("q") or [""])[0][:100]) if history else []
                    if (qs.get("format") or [""])[0] != "txt":
                        return self._send({"turns": turns[-2000:]})
                    data = chat_log.as_text(turns).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/plain; charset=utf-8")
                    self.send_header("Content-Disposition", 'attachment; filename="hikari-chat-{}.txt"'.format(
                        time.strftime("%Y-%m-%d")))
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    return self.wfile.write(data)
                except Exception as e:
                    log("history failed: {}: {}".format(type(e).__name__, e))
                    return self._send({"error": "history failed"}, 500)
            static = _STATIC.get(path)
            if static is not None:
                return self._send_file(static[0], static[1])
            self.send_error(404)

        def do_POST(self):
            if not self._ok() or self._proxied(self.path.partition("?")[0]):
                return
            if self.path.partition("?")[0] == "/pc-alive":  # PC Hikari reporting in (its pairing token)
                n = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(min(n, MAX_BODY)) if n else b""
                try:
                    data = json.loads(body or b"{}")
                    woke = bool(data.get("woke"))  # PC Hikari just heard its wake word
                    news = [str(x)[:300] for x in (data.get("news") or [])[:10]]  # e.g. its self-upgrades
                    want_health = bool(data.get("health"))  # PC asks for the hub self-check (hub/health.py)
                except (ValueError, AttributeError, TypeError):
                    woke, news, want_health = False, [], False
                tok, ip = self.headers.get("X-Hub-Token", ""), self._ip()
                kw = {}
                if woke:
                    kw["woke"] = True
                if news:
                    kw["news"] = news
                ok = bool(pc_alive) and pc_alive(tok, ip, **kw)
                if not ok:
                    return self._send({"error": "not paired"}, 401)
                reply = {"ok": True}
                if want_health and health:
                    try:
                        reply["health"] = health()
                    except Exception as e:  # never break the heartbeat
                        reply["health"] = {"error": str(e)[:200]}
                return self._send(reply)
            path = self.path.partition("?")[0]
            if path == "/camera/preview":  # the camera page's preview switch (phone token)
                if not self._authorized():
                    return self._send({"error": "wrong token"}, 401)
                n = int(self.headers.get("Content-Length") or 0)
                try:  # {"on": bool} = the preview, {"overlay": bool} = the skeleton/overlay drawn on it
                    data = json.loads(self.rfile.read(min(n, MAX_BODY)) or b"{}")
                    if not isinstance(data, dict):
                        raise ValueError
                except ValueError:
                    return self.send_error(400)
                if not camera_preview:
                    return self._send({"error": "no camera on the hub"}, 404)
                return self._send({"ok": True, "reply": camera_preview(data)})
            if path == "/camera/ask":  # "what's this?" from the camera page (phone token)
                if not self._authorized():
                    return self._send({"error": "wrong token"}, 401)
                n = int(self.headers.get("Content-Length") or 0)
                try:
                    data = json.loads(self.rfile.read(min(n, MAX_BODY)) or b"{}")
                    q = str(data.get("q") or "What's this?")[:300]
                except (ValueError, AttributeError):
                    return self.send_error(400)
                if not camera_ask:
                    return self._send({"error": "no camera on the hub"}, 404)
                try:
                    return self._send({"reply": camera_ask(q)})
                except Exception as e:
                    log("camera ask failed: {}: {}".format(type(e).__name__, e))
                    return self._send({"error": "camera ask failed"}, 500)
            if "PC POST " + path in routes:  # PC Hikari (its pairing token): fn(token, body) -> dict, None = 401
                n = int(self.headers.get("Content-Length") or 0)
                try:
                    data = json.loads(self.rfile.read(min(n, MAX_BODY)) or b"{}") if n <= MAX_BODY else None
                except ValueError:
                    data = None
                if not isinstance(data, dict):
                    return self.send_error(400)
                try:
                    out = routes["PC POST " + path](self.headers.get("X-Hub-Token", ""), data)
                except Exception as e:
                    log("{} failed: {}: {}".format(path, type(e).__name__, e))
                    return self._send({"error": "{} failed".format(path)}, 500)
                if out is None:
                    return self._send({"error": "not paired"}, 401)
                return self._send(out if isinstance(out, dict) else {"reply": out})
            if "POST " + path in routes:
                n = int(self.headers.get("Content-Length") or 0)
                try:
                    data = json.loads(self.rfile.read(min(n, MAX_BODY)) or b"{}") if n <= MAX_BODY else None
                except ValueError:
                    data = None
                if not isinstance(data, dict):
                    return self.send_error(400)
                return self._route("POST " + path, data)
            if path not in ("/ask", "/presence", "/agency"):
                return self.send_error(404)
            if not self._authorized():
                return self._send({"error": "wrong token"}, 401)
            n = int(self.headers.get("Content-Length") or 0)
            if n > MAX_BODY:
                return self.send_error(413)
            try:
                data = json.loads(self.rfile.read(n) or b"{}")
            except ValueError:
                data = None
            if not isinstance(data, dict):
                return self.send_error(400)
            if path == "/agency":  # Approve/Deny from the Actions panel
                if not agency:
                    return self._send({"error": "no autonomy on this hub"}, 404)
                try:
                    reply = agency.phone_action(data)
                except Exception as e:
                    log("agency action failed: {}: {}".format(type(e).__name__, e))
                    return self._send({"error": "action failed"}, 500)
                log("iPhone action:", json.dumps(data)[:200], "->", reply)
                return self._send({"ok": True, "reply": reply})
            if path == "/presence":  # arrive/leave-home Shortcut
                state = str(data.get("state", "")).strip().lower()
                if state in ("arrive", "arrived", "home"):
                    state = "home"
                elif state in ("leave", "left", "away"):
                    state = "away"
                else:
                    return self._send({"error": "state must be home or away"}, 400)
                if presence:
                    presence.report(state, "shortcut")
                return self._send({"ok": True, "state": state})
            if presence:
                try:
                    presence.phone_request(self._ip())  # asked over the home Wi-Fi = he's home
                except Exception as e:
                    log("presence: {}".format(e))
            text = str(data.get("text", "")).strip()[:2000]
            if not text:
                return self._send({"reply": ""})
            hide = bool(private) and private(text)  # Lock-in app phrases stay out of the log
            log("You (iPhone):", "(Lock-in)" if hide else text)
            try:
                reply = answer(text) or "Done, sir."
            except Exception as e:
                log("phone answer failed: {}: {}".format(type(e).__name__, e))
                reply = "Sorry sir, something went wrong on the hub."
            log("Hikari (iPhone):", "(Lock-in)" if hide else reply)
            return self._send({"reply": reply})

        def log_message(self, *a):
            pass

    return Handler


class _Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def start(keys, token_path, answer, log, port=None, stats=None, live=None, pc_alive=None, presence=None, history=None,
          camera=None, camera_live=None, camera_preview=None, camera_stats=None, health=None, agency=None,
          camera_photo=None, camera_ask=None, routes=None, private=None):
    """Serve in the background. The server, or None if the port is taken."""
    token = load_token(keys, token_path)
    port = int(port if port is not None else keys.get("PHONE_PORT") or PORT)
    try:
        srv = _Server(("0.0.0.0", port), make_handler(token, answer, log, stats, live, pc_alive, presence, history,
                                                             camera, camera_live, camera_preview, camera_stats, health,
                                                             agency, camera_photo, camera_ask, routes, private))
    except OSError as e:
        log("phone API: couldn't open port {}: {}".format(port, e))
        return None
    threading.Thread(target=srv.serve_forever, daemon=True, name="phone-api").start()
    log("phone API on port {} (token: {})".format(srv.server_address[1], token))
    return srv
