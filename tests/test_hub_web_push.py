"""Web Push to the iPhone app (hub/web_push.py): devices, sending, dead devices, routes, real VAPID key."""
import ast
import base64
import importlib.util
import json
import os

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load():
    spec = importlib.util.spec_from_file_location("web_push", os.path.join(ROOT, "hub", "web_push.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _sub(n):
    return {"endpoint": "https://web.push.apple.com/dev{}".format(n), "keys": {"p256dh": "k{}".format(n), "auth": "a"}}


def test_python_38():
    with open(os.path.join(ROOT, "hub", "web_push.py")) as f:
        ast.parse(f.read(), feature_version=(3, 8))


def test_subscribe_send_and_drop_dead(tmp_path):
    wp = _load()
    sent = []
    status = {"https://web.push.apple.com/dev2": 410}
    p = wp.Push(str(tmp_path), log=lambda *a: None,
                sender=lambda s, body: sent.append((s["endpoint"], json.loads(body))) or status.get(s["endpoint"], 201))
    assert p.subscribe({"endpoint": "http://x", "keys": {}}).get("error")
    assert p.subscribe(_sub(1))["devices"] == 1
    assert p.subscribe(_sub(1))["devices"] == 1  # same phone again: no duplicate
    assert p.subscribe(_sub(2))["devices"] == 2
    assert p.send("Bill due tomorrow", url="/stats.html") == 1
    assert sent[0][1] == {"title": "Hikari", "body": "Bill due tomorrow", "url": "/stats.html", "tag": ""}
    assert [s["endpoint"] for s in p.subs] == [_sub(1)["endpoint"]]  # 410 = gone, dropped
    assert len(wp.Push(str(tmp_path)).subs) == 1  # saved
    assert p.unsubscribe({"endpoint": _sub(1)["endpoint"]})["devices"] == 0
    assert p.send("nobody") == 0


def test_off_switch_and_routes(tmp_path):
    wp = _load()
    keys = {"WEB_PUSH": "0"}
    p = wp.Push(str(tmp_path), keys=lambda: keys, log=lambda *a: None, sender=lambda s, b: 201)
    p.subscribe(_sub(1))
    r = p.routes()
    assert set(r) == {"GET /push/key", "POST /push/subscribe", "POST /push/unsubscribe", "POST /push/test"}
    out = r["GET /push/key"]({})
    assert not out["ok"] and "WEB_PUSH=0" in out["why"]
    assert p.send("x") == 0 and "off" in r["POST /push/test"]({})["reply"]
    keys["WEB_PUSH"] = "1"
    assert r["POST /push/test"]({})["reply"] == "Sent to 1 device."


def test_real_vapid_key_and_encryption(tmp_path):
    pytest.importorskip("pywebpush")
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from pywebpush import WebPusher
    wp = _load()
    p = wp.Push(str(tmp_path), log=lambda *a: None)
    key = p.public_key()
    raw = base64.urlsafe_b64decode(key + "=" * (-len(key) % 4))
    assert len(raw) == 65 and raw[0] == 4  # uncompressed P-256 point, what pushManager.subscribe wants
    assert wp.Push(str(tmp_path)).public_key() == key  # same key after a restart
    # a phone's subscription keys -> the payload encrypts
    phone = ec.generate_private_key(ec.SECP256R1())
    pub = phone.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    sub = {"endpoint": "https://web.push.apple.com/x",
           "keys": {"p256dh": wp._b64url(pub), "auth": wp._b64url(os.urandom(16))}}
    enc = WebPusher(sub).encode(b'{"body": "hi"}', content_encoding="aes128gcm")
    assert enc["body"] and len(enc["body"]) > 16
