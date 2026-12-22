"""Govee Wi-Fi lights (e.g. the H6004 bulb): on/off, brightness and colour.

Used by PC Hikari (skills/govee.py) and the room hub (hub/nano_hub.py), so it
needs only the standard library and runs on Python 3.8.

Two ways in, tried in this order:
  1. LAN control: UDP on the home network. Free, instant, works with no internet.
     Turn it on per light in the Govee Home app: the light > settings (gear) > LAN Control.
  2. The Govee cloud API: free key from the Govee Home app (Profile > Settings >
     Apply for API Key; it's emailed). Put it in .env as GOVEE_API_KEY.

Optional settings (environment / .env):
  GOVEE_IP       the light's address, if finding it on the network doesn't work
  GOVEE_API_KEY  the cloud key (only needed if LAN control isn't available)
"""
import json
import os
import re
import socket
import time
import urllib.request
import uuid

SCAN_GROUP = ("239.255.255.250", 4001)
LISTEN_PORT = 4002
CONTROL_PORT = 4003
CLOUD = "https://openapi.api.govee.com/router/api/v1"
COLOURS = {
    "red": (255, 0, 0), "green": (0, 255, 0), "blue": (0, 0, 255), "yellow": (255, 200, 0),
    "orange": (255, 110, 0), "purple": (140, 0, 255), "violet": (140, 0, 255), "pink": (255, 60, 150),
    "cyan": (0, 255, 255), "teal": (0, 180, 160), "magenta": (255, 0, 255),
}
WHITES = {"warm white": 2700, "warm": 2700, "white": 4000, "cool white": 6500, "cool": 6500,
          "daylight": 6500, "natural": 4000}
_found = {"ip": None, "at": 0.0, "rest": 0.0}  # rest: no LAN search until then (the cloud works, the search found nothing)
LAN_REST = 600
_cloud_device = {}


def _log(*a):
    print("[govee]", *a, flush=True)


# ---------- LAN ----------

def _udp():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    return s


def local_ip():
    """This computer's address on the home network (so the scan goes out the Wi-Fi/Ethernet
    adapter, not a VPN or virtual one, which is what Windows often picks)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return None
    finally:
        s.close()


def scan(wait=2.0):
    """The IP of the first Govee light answering on the LAN, or None."""
    listen = _udp()
    try:
        listen.bind(("", LISTEN_PORT))
    except OSError as e:
        _log("can't listen on", LISTEN_PORT, e)
        listen.close()
        return None
    listen.settimeout(wait)
    send = _udp()
    send.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
    me = local_ip()
    if me:
        try:
            send.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(me))
        except OSError:
            pass
    try:
        msg = {"msg": {"cmd": "scan", "data": {"account_topic": "reserve"}}}
        send.sendto(json.dumps(msg).encode(), SCAN_GROUP)
        data, addr = listen.recvfrom(2048)
        info = json.loads(data.decode()).get("msg", {}).get("data", {})
        return info.get("ip") or addr[0]
    except (OSError, ValueError):
        return None
    finally:
        send.close()
        listen.close()


def lan_ip():
    if os.getenv("GOVEE_IP"):
        return os.getenv("GOVEE_IP")
    if _found["ip"] and time.time() - _found["at"] < 3600:
        return _found["ip"]
    if time.time() < _found["rest"]:  # Dec 22: every light command searched 4 s for a light without LAN Control
        return None
    ip = scan()
    if ip:
        _found.update(ip=ip, at=time.time())
    return ip


def lan_send(cmd, data):
    ip = lan_ip()
    if not ip:
        return False
    s = _udp()
    try:
        s.sendto(json.dumps({"msg": {"cmd": cmd, "data": data}}).encode(), (ip, CONTROL_PORT))
        return True
    except OSError as e:
        _log("LAN send failed:", e)
        _found["ip"] = None
        return False
    finally:
        s.close()


# ---------- cloud ----------

def _cloud(path, key, body=None):
    req = urllib.request.Request(CLOUD + path, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Govee-API-Key": key, "Content-Type": "application/json"},
                                 method="POST" if body is not None else "GET")
    with urllib.request.urlopen(req, timeout=6) as r:
        return json.loads(r.read().decode())


def cloud_device(key):
    if _cloud_device.get("device"):
        return _cloud_device
    for d in _cloud("/user/devices", key).get("data") or []:
        if str(d.get("type", "")).endswith("light") or str(d.get("sku", "")).startswith("H6"):
            _cloud_device.update(sku=d["sku"], device=d["device"])
            return _cloud_device
    return None


def cloud_send(key, kind, instance, value):
    dev = cloud_device(key)
    if not dev:
        return False
    body = {"requestId": uuid.uuid4().hex, "payload": {
        "sku": dev["sku"], "device": dev["device"],
        "capability": {"type": "devices.capabilities." + kind, "instance": instance, "value": value}}}
    out = _cloud("/device/control", key, body)
    if out.get("code") != 200:
        _log("cloud said:", out.get("code"), out.get("msg") or out.get("message"))
    return out.get("code") == 200


def cloud_state(key):
    """{instance: value} the cloud reports for the light now (powerSwitch, brightness, ...)."""
    dev = cloud_device(key)
    if not dev:
        return {}
    body = {"requestId": uuid.uuid4().hex, "payload": {"sku": dev["sku"], "device": dev["device"]}}
    caps = (_cloud("/device/state", key, body).get("payload") or {}).get("capabilities") or []
    return {c.get("instance"): (c.get("state") or {}).get("value") for c in caps}


def cloud_did_it(key, instance, value, tries=2):
    """True if the light now shows the change. The cloud often times out or sends no answer while
    the light still switches, so check its state before saying it failed."""
    for i in range(tries):
        time.sleep(1.0 + i)
        try:
            if cloud_state(key).get(instance) == value:
                return True
        except Exception as e:
            _log("state check failed:", e)
    return False


# ---------- what Hikari calls ----------

def _now(key):
    """What the light is at, as far as we know: {"on": bool or None, "level": percent or None}."""
    if time.time() - _set["at"] < 20 and _set["on"] is not None:  # the cloud's answer lags a change by seconds
        return {"on": _set["on"], "level": _set["level"]}
    try:
        got = cloud_state(key) if key else {}
    except Exception as e:
        _log("state check failed:", e)
        got = {}
    power, level = got.get("powerSwitch"), got.get("brightness")
    return {"on": bool(power) if power is not None else _set["on"],
            "level": int(level) if isinstance(level, (int, float)) and level else _set["level"]}


def control(action, value=None, key=None):
    """action: on, off, brightness (1-100), step (+/- percent), state, colour (name), or kelvin. The spoken reply."""
    key = key if key is not None else os.getenv("GOVEE_API_KEY", "")
    if action == "state":
        now = _now(key)
        if now["on"] is None:
            return "I can't tell from here, sir."
        return "The light is {}, sir{}.".format("on" if now["on"] else "off", ", at {} percent".format(
            now["level"]) if now["on"] and now["level"] else "")
    if action == "step":  # from the level we last set; else the one the cloud reports
        level = _set["level"] or _now(key)["level"] or 50
        return control("brightness", max(5, min(100, level + int(value))), key)
    if action in ("on", "off"):
        lan = ("turn", {"value": 1 if action == "on" else 0})
        cloud = ("on_off", "powerSwitch", 1 if action == "on" else 0)
        done = "Light {}, sir.".format(action)
    elif action == "brightness":
        level = max(1, min(100, int(value)))
        lan = ("brightness", {"value": level})
        cloud = ("range", "brightness", level)
        done = "Light at {} percent, sir.".format(level)
    elif action == "colour" and value in WHITES:
        return control("kelvin", WHITES[value], key)
    elif action == "colour" and value in COLOURS:
        r, g, b = COLOURS[value]
        lan = ("colorwc", {"color": {"r": r, "g": g, "b": b}, "colorTemInKelvin": 0})
        cloud = ("color_setting", "colorRgb", (r << 16) + (g << 8) + b)
        done = "Light set to {}, sir.".format(value)
    elif action == "kelvin":
        k = max(2000, min(9000, int(value)))
        lan = ("colorwc", {"color": {"r": 0, "g": 0, "b": 0}, "colorTemInKelvin": k})
        cloud = ("color_setting", "colorTemperatureK", k)
        done = "Light set to {}, sir.".format("warm white" if k < 3500 else "white")
    else:
        return "I don't know that light setting, sir."
    _set.update(on=action != "off", at=time.time())
    if action == "brightness":
        _set["level"] = level
    if lan_send(*lan):
        if action in ("brightness", "colour", "kelvin"):
            lan_send("turn", {"value": 1})
        return done
    if key:
        try:
            if cloud_send(key, *cloud):
                _found["rest"] = time.time() + LAN_REST
                return done
        except Exception as e:
            _log("cloud failed:", e)
        _found["rest"] = 0.0
        # No answer (or an error) doesn't mean it didn't happen: look before saying so.
        if cloud_did_it(key, cloud[1], cloud[2]):
            return done
        _set["at"] = 0.0
        return "The light didn't answer, sir."
    return ("I can't find the light, sir. Turn on LAN Control for it in the Govee Home app, "
            "or add a Govee API key.")


_LIGHT = r"(?:the |my |bedroom |room )*(?:lights?|bulb|govee|lamp light)"


def parse(text):
    """(action, value) for a plain light command ("lights off", "dim the light to 30"), else None."""
    t = re.sub(r"[^\w\s%]", " ", (text or "").lower())
    t = re.sub(r"^\s*(?:hey\s+)?jarvis\s+", "", t)
    t = re.sub(r"\s+", " ", t).strip()
    t = re.sub(r"\s*(?:please|for me|jarvis|actually|now|again)$", "", t).strip()
    t = re.sub(r"^(?:actually|now|ok|okay|and) ", "", t)
    t = re.sub(r"^(?:(?:can|could|would|will) you (?:please )?|please )", "", t)
    t = re.sub(r"\b(?:back|again) (on|off)\b", r"\1", t)        # "turn my light back on"
    t = re.sub(r"\b(on|off) (?:back|again)\b", r"\1", t)
    t = re.sub(r" (?:down|up) to ", " to ", t)                      # "turn them down to 50%"
    if not re.search(r"\b(?:lights?|bulb|govee)\b", t):
        # "Turn it back on" / "turn them down to 50%" straight after a light command means the light.
        alone = _ALONE.fullmatch(t) if time.time() - _last["at"] <= FOLLOW_SECONDS else None
        if alone:  # "brighter" right after a light command
            _last["at"] = time.time()
            return "step", 20 if alone.group(2) else -20
        if time.time() - _last["at"] > FOLLOW_SECONDS or not re.fullmatch(
                r"(?:turn|switch|shut|put|set|dim) (?:it|them)(?: (?:on|off)| to \d{1,3} ?(?:%|percent)?)?", t):
            return None
        t = re.sub(r"\b(?:it|them)\b", "the lights", t)
    found = _parse(t)
    if found:
        _last["at"] = time.time()
    return found


FOLLOW_SECONDS = 180     # "turn it back on" counts as the light for this long after a light command
_last = {"at": 0.0}
_set = {"on": None, "level": None, "at": 0.0}  # what we last told the light
_BIT = r"(?: (?:a (?:little|bit|little bit)|a tad|some|slightly|more))*"
_DIMMER = re.compile(r"(?:dim|lower) " + _LIGHT + r" (?:a (?:little|bit|little bit)|a tad|slightly|more|some more)(?: more)?|"
                     r"(?:make |turn )?" + _LIGHT + _BIT + r" dimmer|(?:turn|bring) " + _LIGHT + r" down" + _BIT + r"|"
                     r"(?:turn|bring) down " + _LIGHT + _BIT)
_BRIGHTER = re.compile(r"(?:brighten|raise) " + _LIGHT + r" (?:up )?(?:a (?:little|bit|little bit)|a tad|slightly|more|some more)(?: more)?|"
                       r"(?:make |turn )?" + _LIGHT + r" (?:a (?:little|bit|little bit)|a tad|slightly) brighter|"
                       r"(?:turn|bring) " + _LIGHT + r" up" + _BIT + r"|(?:turn|bring) up " + _LIGHT + _BIT)
_STATE = re.compile(r"(?:is|are) " + _LIGHT + r" (?:still )?(?:on|off)|(?:what(?:'?s| is)|how bright (?:is|are)) " + _LIGHT
                    + r"(?: at| on| set to)*")
_ALONE = re.compile(r"(?:a (?:little|bit) )?(?:(dimmer)|(brighter))|dim (?:it|them) (?:a (?:little|bit)|more)")


def _parse(t):
    if _STATE.fullmatch(t):
        return "state", None
    if _BRIGHTER.fullmatch(t):
        return "step", 20
    if _DIMMER.fullmatch(t) and not re.fullmatch(_LIGHT + r" dimmer", t):
        return "step", -20
    m = re.fullmatch(r"(?:turn|switch|shut|put) (on|off) " + _LIGHT + "|(?:turn|switch|shut|put) " + _LIGHT
                     + r" (on|off)|" + _LIGHT + r" (on|off)", t)
    if m:
        return (m.group(1) or m.group(2) or m.group(3)), None
    m = re.fullmatch(r"(open|close) " + _LIGHT, t)
    if m:
        return ("on" if m.group(1) == "open" else "off"), None
    m = re.fullmatch(r"(?:set |dim |turn |put )?" + _LIGHT + r" (?:brightness )?(?:to |at )?(\d{1,3}) ?(?:%|percent)?|"
                     r"(?:set |dim |turn |put )?(?:the )?brightness (?:of " + _LIGHT + r" )?(?:to |at )?(\d{1,3}) ?(?:%|percent)?|"
                     r"dim " + _LIGHT + r" (?:to |at )?(\d{1,3}) ?(?:%|percent)?", t)
    if m:
        return "brightness", int(m.group(1) or m.group(2) or m.group(3))
    if re.fullmatch(r"(?:dim|lower) " + _LIGHT + r"|" + _LIGHT + r" dimmer", t):
        return "brightness", 30
    if re.fullmatch(r"(?:brighten|brighter) " + _LIGHT + r"|(?:set |turn |put |make )?" + _LIGHT
                    + r" (?:brightness )?(?:all the way )?(?:up )?(?:to |at |on )?(?:the )?"
                    r"(?:brighter|full|max|maximum|fully bright|full brightness|max brightness)(?: brightness)?|"
                    r"(?:set |turn )?(?:max|maximum|full) (?:brightness )?(?:on |for )?" + _LIGHT + r"|"
                    r"(?:turn )?" + _LIGHT + r" all the way up", t):
        return "brightness", 100
    if re.fullmatch(r"(?:set |turn |put )?" + _LIGHT + r" (?:brightness )?(?:all the way )?(?:down )?(?:to |at )?"
                    r"(?:the )?(?:min|minimum|lowest)(?: brightness)?", t):
        return "brightness", 1
    names = "|".join(sorted(list(COLOURS) + list(WHITES), key=len, reverse=True))
    m = re.fullmatch(r"(?:make|turn|set|change|put) " + _LIGHT + r" (?:to |colour |color )*(" + names + r")|"
                     + _LIGHT + r" (?:to )?(" + names + r")", t)
    if m:
        return "colour", m.group(1) or m.group(2)
    return None


def handle(text, key=None):
    """The spoken reply if the text is a light command, else None."""
    found = parse(text)
    return control(found[0], found[1], key) if found else None


if __name__ == "__main__":
    # python govee.py  -> checks the light can be found, and says why not
    ip = os.getenv("GOVEE_IP") or scan(3.0)
    if ip:
        print("Found the Govee light at", ip, "- turning it on.")
        print(control("on"))
    else:
        print("No Govee light answered on the network (this PC is {}).".format(local_ip()))
        print("1. Govee Home app > the bulb > gear > LAN Control: on (bulb on the same Wi-Fi).")
        print("2. Windows Firewall may block the reply: see the README's Govee section.")
        print("3. Or set GOVEE_IP (router's device list) or GOVEE_API_KEY in .env.")
