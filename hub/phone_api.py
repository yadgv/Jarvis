"""Talk to Hikari from the iPhone (Siri Shortcut now, home-screen web app later).

The room hub is always on, so the phone talks to it. The hub answers what it can
(lights, music, routines, timers) and hands the rest to PC Hikari when the PC is up,
else to the free brains: the same path as talking to it in the room.

  GET  /ping              {"hikari": true}
  POST /ask {"text": ..}  {"reply": ..}   header: Authorization: Bearer <PHONE_TOKEN>

Only home-network and Tailscale (100.64.0.0/10) addresses get in, and every ask needs
the token. The token is PHONE_TOKEN in keys.env, or one made on first start and saved
in ~/.jarvis-hub/phone_token (printed in the log). Runs on Python 3.8 (the Nano)."""
import hmac
import http.server
import ipaddress
import json
import os
import secrets
import socketserver
import threading

PORT = 47332
MAX_BODY = 16 * 1024
TAILSCALE = ipaddress.ip_network("100.64.0.0/10")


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


def make_handler(token, answer, log):
    class Handler(http.server.BaseHTTPRequestHandler):
        def _send(self, obj, code=200):
            data = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _ok(self):
            if not allowed_address(self.client_address[0]):
                self.send_error(403)
                return False
            return True

        def do_GET(self):
            if not self._ok():
                return
            if self.path.partition("?")[0] == "/ping":
                return self._send({"hikari": True})
            self.send_error(404)

        def do_POST(self):
            if not self._ok():
                return
            if self.path.partition("?")[0] != "/ask":
                return self.send_error(404)
            got = self.headers.get("Authorization", "").replace("Bearer", "", 1).strip()
            if not got or not hmac.compare_digest(got, token):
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
            text = str(data.get("text", "")).strip()[:2000]
            if not text:
                return self._send({"reply": ""})
            log("You (iPhone):", text)
            try:
                reply = answer(text) or "Done, sir."
            except Exception as e:
                log("phone answer failed: {}: {}".format(type(e).__name__, e))
                reply = "Sorry sir, something went wrong on the hub."
            log("Hikari (iPhone):", reply)
            return self._send({"reply": reply})

        def log_message(self, *a):
            pass

    return Handler


class _Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def start(keys, token_path, answer, log, port=None):
    """Serve in the background. The server, or None if the port is taken."""
    token = load_token(keys, token_path)
    port = int(port if port is not None else keys.get("PHONE_PORT") or PORT)
    try:
        srv = _Server(("0.0.0.0", port), make_handler(token, answer, log))
    except OSError as e:
        log("phone API: couldn't open port {}: {}".format(port, e))
        return None
    threading.Thread(target=srv.serve_forever, daemon=True, name="phone-api").start()
    log("phone API on port {} (token: {})".format(srv.server_address[1], token))
    return srv
