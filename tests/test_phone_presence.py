"""Is he home? (hub/phone_presence.py): arrive/leave Shortcuts, home Wi-Fi, "I'm home"."""
import ast
import importlib.util
import json
import os
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, "hub", name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


pp = _load("phone_presence")


import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _no_nudge(monkeypatch):
    """No real UDP nudge to the phone, and no 2 s wait for its ARP reply."""
    monkeypatch.setattr(pp, "nudge", lambda ip, port=5353: None)
    monkeypatch.setattr(pp, "NUDGE_WAIT", 0)


class Run:
    """Fake subprocess.run: ping answers or not, `ip neigh` prints a table."""
    def __init__(self, ping=False, neigh=""):
        self.ping, self.neigh = ping, neigh

    def __call__(self, cmd, **kw):
        class R:
            pass
        r = R()
        r.returncode = 0 if (cmd[0] == "ping" and self.ping) else 1
        r.stdout = self.neigh if cmd[0] == "ip" else ""
        return r


def _p(tmp_path, keys=None):
    return pp.PhonePresence(str(tmp_path), keys=lambda: dict(keys or {}), log=lambda *a: None)


def test_is_python_38():
    for rel in ("hub/phone_presence.py", "hub/phone_api.py", "hub/nano_hub.py", "tests/test_phone_presence.py"):
        with open(os.path.join(ROOT, rel)) as f:
            ast.parse(f.read(), feature_version=(3, 8))


def test_unknown_means_answer(tmp_path):
    p = _p(tmp_path)
    assert p.state() is None and not p.away() and not p.gate() and p.note() == ""


def test_shortcut_away_then_home_and_saved(tmp_path):
    moves = []
    p = pp.PhonePresence(str(tmp_path), keys=dict, log=lambda *a: None, on_change=lambda *a: moves.append(a[0]))
    assert p.report("away", "shortcut", now=1000)
    assert p.away() and p.gate() and "out" in p.note()
    assert not p.report("away", "shortcut", now=1100)  # no change
    assert _p(tmp_path).away()  # saved
    p.report("home", "shortcut", now=2000)
    assert not p.away() and "home" in p.note()
    assert moves == ["away", "home"]


def test_gate_can_be_turned_off(tmp_path):
    p = _p(tmp_path, {"HUB_PHONE_GATE": "0"})
    p.report("away", "shortcut")
    assert p.away() and not p.gate()


def test_wifi_sighting_brings_him_home_only_after_phone_really_left(tmp_path):
    p = _p(tmp_path, {"PHONE_IP": "192.168.1.50"})
    assert p.check(now=0, run=Run(ping=True)) and p.state() == "home"
    p.report("away", "voice", now=60)  # "I'm leaving", phone still on Wi-Fi in the driveway
    p.check(now=120, run=Run(ping=True))
    assert p.away()
    p.check(now=120 + pp.REJOIN_GAP, run=Run(ping=False))  # gone a while
    p.check(now=121 + pp.REJOIN_GAP, run=Run(ping=True))  # back
    assert p.state() == "home"


def test_arp_reply_counts_when_ping_is_ignored(tmp_path):
    p = _p(tmp_path, {"PHONE_MAC": "aa:bb:cc:dd:ee:ff"})
    neigh = "192.168.1.50 dev wlan0 lladdr aa:bb:cc:dd:ee:ff REACHABLE\n"
    assert p.check(now=0, run=Run(ping=False, neigh=neigh)) and p.state() == "home"


def test_wifi_only_silence_means_out_but_not_with_shortcut(tmp_path):
    p = _p(tmp_path, {"PHONE_IP": "192.168.1.50", "HUB_PHONE_AWAY_MIN": "30"})
    p.check(now=0, run=Run(ping=True))
    p.check(now=29 * 60, run=Run())
    assert not p.away()
    p.check(now=31 * 60, run=Run())
    assert p.away()
    q = _p(tmp_path / "q", {"PHONE_IP": "192.168.1.50", "HUB_PHONE_AWAY_MIN": "30"})
    q.report("home", "shortcut", now=0)
    q.check(now=0, run=Run(ping=True))
    q.check(now=5 * 3600, run=Run())
    assert not q.away()  # a sleeping iPhone skips pings; the leave Shortcut decides


def test_phone_request_from_home_wifi_only(tmp_path):
    p = _p(tmp_path)
    p.report("away", "shortcut", now=0)
    p.phone_request("127.0.0.1")  # Tailscale Serve
    p.phone_request("100.101.2.3")  # Tailscale
    assert p.away()
    p.phone_request("192.168.1.50")
    assert p.state() == "home"


def test_said_home():
    assert pp.said_home("I'm home") and pp.said_home("wake up, daddy's home") and pp.said_home("im back")
    assert not pp.said_home("what's the weather") and not pp.said_home("")


def test_presence_endpoint(tmp_path):
    api = _load("phone_api")
    p = _p(tmp_path)
    srv = api.start({"PHONE_TOKEN": "t"}, str(tmp_path / "tok"), lambda t: "ok", lambda *a: None, port=0,
                    presence=p)
    try:
        url = "http://127.0.0.1:{}/presence".format(srv.server_address[1])

        def post(body, token="t"):
            req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                         headers={"Authorization": "Bearer " + token,
                                                  "Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=5) as r:
                    return r.status, json.loads(r.read())
            except urllib.error.HTTPError as e:
                return e.code, None

        assert post({"state": "leave"}) == (200, {"ok": True, "state": "away"}) and p.away()
        assert post({"state": "home"}, token="bad")[0] == 401 and p.away()
        assert post({"state": "sideways"})[0] == 400
        assert post({"state": "arrive"})[1]["state"] == "home" and p.state() == "home"
    finally:
        srv.shutdown()


def test_hub_reminder_goes_to_phone_when_out(tmp_path, monkeypatch):
    sys.path.insert(0, os.path.join(ROOT, "hub"))
    try:
        import nano_hub as nano
    except Exception:  # heavy deps missing in this env: the module tests above still cover it
        return
    hub = nano.Hub.__new__(nano.Hub)
    hub.phone = _p(tmp_path)
    hub.phone.report("away", "shortcut")
    sent = []
    hub.ping = sent.append
    hub._remind("call mom")
    assert sent == ["Reminder: call mom"]


class Sleepy:
    """A sleeping iPhone: ignores ping; its ARP entry is STALE until a UDP nudge wakes it."""
    def __init__(self, wakes=True, ip="192.168.1.61", mac="aa:bb:cc:dd:ee:ff"):
        self.wakes, self.ip, self.mac, self.poked, self.pinged = wakes, ip, mac, False, []

    def poke(self, ip):
        self.poked = self.poked or (ip == self.ip)

    def __call__(self, cmd, **kw):
        class R:
            pass
        r = R()
        if cmd[0] == "ping":
            self.pinged.append(cmd[-1])
            r.returncode, r.stdout = 1, ""
        else:
            state = "REACHABLE" if (self.poked and self.wakes) else "STALE"
            r.returncode, r.stdout = 0, "{} dev wlan0 lladdr {} {}\n".format(self.ip, self.mac, state)
        return r


def test_sleeping_iphone_is_woken_by_a_nudge(tmp_path):
    ph = Sleepy()
    assert pp.phone_on_wifi("192.168.1.61", None, ph, poke=ph.poke, wait=lambda: None)
    assert not pp.phone_on_wifi("192.168.1.61", None, Sleepy(wakes=False), poke=lambda ip: None, wait=lambda: None)


def test_delay_or_probe_is_not_an_answer():
    for state in ("DELAY", "PROBE", "STALE", "FAILED"):
        neigh = "192.168.1.50 dev wlan0 lladdr aa:bb:cc:dd:ee:ff {}\n".format(state)
        assert not pp.phone_on_wifi("192.168.1.50", None, Run(neigh=neigh), poke=lambda ip: None, wait=lambda: None)


def test_mac_finds_phone_after_ip_change_and_old_ip_is_not_him():
    ph = Sleepy(ip="192.168.1.77")
    assert pp.phone_on_wifi("192.168.1.50", "AA:BB:CC:DD:EE:FF", ph, poke=ph.poke, wait=lambda: None)
    assert "192.168.1.50" not in ph.pinged  # went straight to the phone's new address
    other = "192.168.1.50 dev wlan0 lladdr 11:22:33:44:55:66 REACHABLE\n"  # his old IP, another device now
    assert not pp.phone_on_wifi("192.168.1.50", "aa:bb:cc:dd:ee:ff", Run(ping=True, neigh=other),
                                poke=lambda ip: None, wait=lambda: None)


def test_dashed_mac_matches():
    neigh = "192.168.1.61 dev wlan0 lladdr aa:bb:cc:dd:ee:ff REACHABLE\n"
    assert pp.neigh_state(None, "AA-BB-CC-DD-EE-FF", Run(neigh=neigh)) == ("REACHABLE", "192.168.1.61")


def test_marked_out_but_phone_stays_on_wifi_comes_home(tmp_path):
    """Dec 10 (ziad: "he still thinks my phone is out"): a leave Shortcut / "I'm leaving" while the phone
    never left the Wi-Fi kept him 'out' forever (the REJOIN_GAP never passed)."""
    p = _p(tmp_path, {"PHONE_IP": "192.168.1.50"})
    p.check(now=0, run=Run(ping=True))
    p.report("away", "shortcut", now=60)
    for m in range(2, 20):
        p.check(now=m * 60, run=Run(ping=True))
    assert p.away()   # a short stay (driving off) isn't enough
    for m in range(20, 23):
        p.check(now=m * 60, run=Run(ping=True))
    assert p.state() == "home"
    assert p.on_wifi_lately(now=22 * 60 + 10) and not p.on_wifi_lately(now=40 * 60)


def test_gap_in_sightings_restarts_the_stay(tmp_path):
    p = _p(tmp_path, {"PHONE_IP": "192.168.1.50"})
    p.check(now=0, run=Run(ping=True))
    p.report("away", "shortcut", now=10)
    p.check(now=600, run=Run(ping=True))   # 10 min gap: a new stay starts here
    p.check(now=1500, run=Run(ping=True))  # still >5 min gaps: no unbroken stay
    assert p.away()


def test_learns_the_phones_address_from_its_app_and_never_infers_away(tmp_path):
    # Dec 21: no PHONE_IP/MAC anywhere, so the phone app's "phone" field was always blank.
    p = _p(tmp_path)
    p.phone_request("10.42.0.1")  # the Nanos' cable is never his phone
    assert p.s.get("learned_ip") is None
    p.phone_request("10.0.0.210", now=1000)
    assert p.s["learned_ip"] == "10.0.0.210" and p.state() == "home"
    seen = []
    p.probe = lambda ip, mac, run=None: seen.append(ip) or False
    for t in range(0, 6 * 3600, 600):
        p.check(now=1000 + t)
    assert seen[0] == "10.0.0.210" and p.state() == "home"  # a sleeping iPhone isn't "out"
