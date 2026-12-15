"""Real push notifications to the iPhone home-screen app (Web Push; ziad, Dec 15 wave 2).

iOS 16.4+ delivers Web Push to a web app added to the Home Screen (HTTPS: tailscale serve). The hub keeps a VAPID
key pair (~/.jarvis-hub/vapid_private.pem, made once) and the phone's subscriptions (push_subs.json). Hub.ping
(important email, reminders while he's out, alerts) now also pushes; Telegram stays as the backup.

  GET  /push/key          {"ok": bool, "key": <applicationServerKey>, "devices": n, "why": ".."}
  POST /push/subscribe    the browser's PushSubscription JSON (+ "name")
  POST /push/unsubscribe  {"endpoint": ..}
  POST /push/test         sends "Push works, sir." to every device

Needs `pywebpush<2.2` (+ py-vapid, cryptography) in the hub venv (install_nano.sh); without it /push/key says why
and nothing else changes. WEB_PUSH=0 in keys.env turns it off. Python 3.8."""
import base64
import json
import os
import threading
import time

MAX_DEVICES = 8
SUB_DEFAULT = "https://github.com/yadgv/Jarvis"  # VAPID "sub" claim: Apple wants a mailto: or https: URL


def _b64url(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _libs():
    """(webpush, WebPushException, Vapid) or None when pywebpush isn't installed."""
    try:
        from pywebpush import webpush, WebPushException
        from py_vapid import Vapid02
        return webpush, WebPushException, Vapid02
    except Exception:
        return None


class Push:
    def __init__(self, folder, keys=dict, log=print, sender=None):
        """sender(sub, payload_str) -> HTTP status (tests); default = pywebpush."""
        self.key_path = os.path.join(folder, "vapid_private.pem")
        self.subs_path = os.path.join(folder, "push_subs.json")
        self.keys, self.log, self.sender = keys, log, sender
        self.lock = threading.Lock()
        self._pub = None
        try:
            with open(self.subs_path) as f:
                subs = json.load(f)
            self.subs = [s for s in subs if isinstance(s, dict) and s.get("endpoint")] if isinstance(subs, list) else []
        except (OSError, ValueError):
            self.subs = []

    def enabled(self):
        return str((self.keys() or {}).get("WEB_PUSH", "1")).strip() not in ("0", "off", "false", "no")

    def why_not(self):
        if not self.enabled():
            return "Push is off (WEB_PUSH=0 in keys.env)."
        if self.sender is None and _libs() is None:
            return "The hub needs pywebpush: re-run install_nano.sh (or pip install 'pywebpush<2.2' in the hub venv)."
        return ""

    def _save(self):
        try:
            with open(self.subs_path, "w") as f:
                json.dump(self.subs, f)
            os.chmod(self.subs_path, 0o600)
        except OSError as e:
            self.log("push: couldn't save devices: {}".format(e))

    def public_key(self):
        """The applicationServerKey for pushManager.subscribe (base64url), making the key pair the first time."""
        if self._pub:
            return self._pub
        libs = _libs()
        if libs is None:
            return None
        Vapid = libs[2]
        from cryptography.hazmat.primitives import serialization
        with self.lock:
            if os.path.exists(self.key_path):
                v = Vapid.from_file(self.key_path)
            else:
                v = Vapid()
                v.generate_keys()
                v.save_key(self.key_path)
                try:
                    os.chmod(self.key_path, 0o600)
                except OSError:
                    pass
                self.log("push: made the hub's push key")
            raw = v.public_key.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
        self._pub = _b64url(raw)
        return self._pub

    # --- devices -------------------------------------------------------------------------------------------
    def subscribe(self, data):
        sub = {"endpoint": str(data.get("endpoint") or ""), "keys": data.get("keys") or {}}
        k = sub["keys"]
        if not sub["endpoint"].startswith("https://") or not isinstance(k, dict) or not k.get("p256dh") or not k.get("auth"):
            return {"error": "That isn't a push subscription."}
        sub["keys"] = {"p256dh": str(k["p256dh"]), "auth": str(k["auth"])}
        sub["name"] = str(data.get("name") or "iPhone")[:40]
        sub["since"] = int(time.time())
        with self.lock:
            self.subs = [s for s in self.subs if s["endpoint"] != sub["endpoint"]][-(MAX_DEVICES - 1):] + [sub]
            self._save()
        self.log("push: device added ({}), {} in all".format(sub["name"], len(self.subs)))
        return {"ok": True, "devices": len(self.subs)}

    def unsubscribe(self, data):
        ep = str(data.get("endpoint") or "")
        with self.lock:
            before = len(self.subs)
            self.subs = [s for s in self.subs if s["endpoint"] != ep]
            self._save()
        return {"ok": True, "removed": before - len(self.subs), "devices": len(self.subs)}

    # --- sending -------------------------------------------------------------------------------------------
    def _send_one(self, sub, payload):
        if self.sender is not None:
            return self.sender(sub, payload)
        libs = _libs()
        if libs is None:
            return 0
        webpush, WebPushException, _ = libs
        self.public_key()  # make sure the key file exists
        claims = {"sub": str((self.keys() or {}).get("WEB_PUSH_SUB") or SUB_DEFAULT)}
        try:
            r = webpush({"endpoint": sub["endpoint"], "keys": sub["keys"]}, payload,
                        vapid_private_key=self.key_path, vapid_claims=claims, ttl=6 * 3600, timeout=10,
                        headers={"Urgency": "high"})
            return getattr(r, "status_code", 201)
        except WebPushException as e:
            return getattr(getattr(e, "response", None), "status_code", 0) or 0

    def send(self, body, title="Hikari", url="/", tag=None):
        """Push to every device. How many got it. Dead subscriptions (404/410) are dropped."""
        if not self.subs or self.why_not():
            return 0
        payload = json.dumps({"title": title, "body": str(body)[:300], "url": url, "tag": tag or ""})
        ok, dead = 0, []
        for sub in list(self.subs):
            try:
                status = self._send_one(sub, payload)
            except Exception as e:
                self.log("push failed: {}: {}".format(type(e).__name__, e))
                continue
            if status in (404, 410):
                dead.append(sub["endpoint"])
            elif 200 <= int(status or 0) < 300:
                ok += 1
            else:
                self.log("push: {} said {}".format(sub["endpoint"].split("/")[2], status))
        if dead:
            with self.lock:
                self.subs = [s for s in self.subs if s["endpoint"] not in dead]
                self._save()
            self.log("push: dropped {} old device(s)".format(len(dead)))
        return ok

    def send_soon(self, body, **kw):
        """send() in the background (Hub.ping must not wait on Apple)."""
        if self.subs:
            threading.Thread(target=self.send, args=(body,), kwargs=kw, daemon=True, name="web-push").start()

    # --- phone routes --------------------------------------------------------------------------------------
    def routes(self):
        def key(_q):
            why = self.why_not()
            try:
                pub = None if why else self.public_key()
            except Exception as e:
                why, pub = "Couldn't make the push key: {}".format(e), None
            return {"ok": bool(pub), "key": pub or "", "devices": len(self.subs), "why": why}

        def test(_d):
            n = self.send("Push works, sir.", tag="test")
            return {"reply": "Sent to {} device{}.".format(n, "" if n == 1 else "s") if n else
                    (self.why_not() or "No device got it. Turn notifications on again in Settings.")}
        return {"GET /push/key": key, "POST /push/subscribe": self.subscribe,
                "POST /push/unsubscribe": self.unsubscribe, "POST /push/test": test}
