"""Deal finder (Dec 15): the shared core, the PC skill and the hub."""
import importlib.util
import json
import os
import py_compile

import deals

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

HITS = {
    "airpods pro price Canada": [
        ("Apple AirPods Pro 2 - Best Buy", "Now $249.99", "https://www.bestbuy.ca/en-ca/product/airpods-pro"),
        ("AirPods Pro case cover", "$9.99 silicone", "https://www.amazon.ca/case"),
        ("AirPods Pro review", "Great buds", "https://www.youtube.com/watch?v=1"),
    ],
    "airpods pro deal sale Canada": [
        ("AirPods Pro 2 on sale - Amazon.ca", "deal", "https://www.amazon.ca/airpods-pro-2"),
        ("Apple AirPods Pro US", "$199.00", "https://www.example.com/airpods-pro"),
        ("AirPods Pro at Best Buy again", "$259.99", "https://www.bestbuy.ca/en-ca/other"),
    ],
}
PAGES = {"https://www.amazon.ca/airpods-pro-2": '<script>{"price": "229.00"}</script>'}


def _search(q):
    return HITS.get(q, [])


def _fetch(url):
    return PAGES.get(url, "")


def test_python_38():
    py_compile.compile(os.path.join(ROOT, "deals.py"), doraise=True)


def test_wants():
    assert deals.wants("find me a good deal on AirPods Pro") == ("airpods pro", False)
    assert deals.wants("Hikari, find the best price for a PS5") == ("ps5", False)
    assert deals.wants("where can I buy a Nintendo Switch 2") == ("nintendo switch 2", False)
    assert deals.wants("cheapest 3D printer under $300") == ("3d printer", False)
    assert deals.wants("find this") == ("", True)
    assert deals.wants("can you find this online for me") == ("", True)
    assert deals.wants("find me deals on what I'm holding") == ("", True)
    for no in ("find this file", "watch the price of this", "what's the weather", "find my notes"):
        assert deals.wants(no) is None, no
    assert deals.budget_of("under $300") == 300.0 and deals.budget_of("a chair") is None


def test_find_picks_canadian_cheapest_one_per_store():
    picks = deals.find("airpods pro", search=_search, fetch=_fetch)
    assert [p["store"] for p in picks] == ["amazon.ca", "bestbuy.ca", "example.com"]
    assert picks[0]["price"] == 229.0 and picks[1]["price"] == 249.99   # page markup beats no snippet price
    assert all("youtube" not in p["url"] for p in picks)                # not a shop
    assert all(p["url"] != "https://www.amazon.ca/case" for p in picks)  # $9.99 case = accessory outlier


def test_budget_and_message():
    picks = deals.find("airpods pro", search=_search, fetch=_fetch, budget=225)
    assert [p["store"] for p in picks] == ["amazon.ca", "example.com"]
    msg = deals.message("airpods pro", picks)
    assert "https://www.amazon.ca/airpods-pro-2" in msg and "$229.00" in msg and "not a Canadian store" in msg
    assert deals.spoken("airpods pro", picks).startswith("Best deal on airpods pro I found is $229.00 at amazon.ca")
    assert "couldn't find" in deals.spoken("x", [])


def test_identify():
    assert deals.identify(lambda q: "Sony WH-1000XM5 headphones, sir.") == "Sony WH-1000XM5 headphones"
    assert deals.identify(lambda q: "NONE") is None
    assert deals.identify(lambda q: None) is None


def test_search_html_parses_duckduckgo():
    html = ('<a rel="nofollow" class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fwww.bestbuy.ca%2Fx&rut=1">'
            'AirPods <b>Pro</b></a><a class="result__snippet" href="#">Only $249.99</a>'
            '<a class="result__a" href="https://www.amazon.ca/y">Amazon</a>')

    class R:
        ok, text = True, html
    out = deals.search_html("q", post=lambda *a, **k: R())
    assert out == [("AirPods Pro", "Only $249.99", "https://www.bestbuy.ca/x"), ("Amazon", "", "https://www.amazon.ca/y")]


def test_pc_skill_sends_to_phone_then_opens(monkeypatch, tmp_path):
    from skills import deal_finder
    monkeypatch.setattr(deal_finder.config, "MEMORY_DIR", str(tmp_path))
    sent = []
    monkeypatch.setattr(deal_finder, "_phone", lambda text: sent.append(text) or True)
    out = deal_finder.find_deals({"item": "airpods pro"}, search=_search, fetch=_fetch)
    assert "Sent the links to your phone" in out and "open them on the PC" in out
    assert sent and "amazon.ca/airpods-pro-2" in sent[0]
    assert deal_finder.offer_waiting()
    opened = []
    assert deal_finder.open_deal_links({}, opener=opened.append).startswith("Opened 3 deals")
    assert len(opened) == 3 and not deal_finder.offer_waiting()
    assert json.load(open(tmp_path / "deals_last.json"))["item"] == "airpods pro"


def test_pc_skill_camera(monkeypatch, tmp_path):
    from skills import deal_finder
    monkeypatch.setattr(deal_finder.config, "MEMORY_DIR", str(tmp_path))
    monkeypatch.setattr(deal_finder, "_camera_item", lambda: ("airpods pro", None))
    monkeypatch.setattr(deal_finder, "_phone", lambda text: True)
    assert "amazon.ca" in deal_finder.find_deals({"use_camera": True}, search=_search, fetch=_fetch)
    monkeypatch.setattr(deal_finder, "_camera_item", lambda: (None, "The camera is off, sir."))
    assert deal_finder.find_deals({"use_camera": True}) == "The camera is off, sir."


def test_route(monkeypatch):
    import skills
    plan = skills.route("find this online for me")
    assert ("find_deals", {"item": "", "use_camera": True, "budget": ""}) in plan["direct"]
    assert "look_with_camera" in plan["exclude"]
    monkeypatch.setattr(skills.deal_finder, "offer_waiting", lambda: True)
    assert ("open_deal_links", {}) in skills.route("yes please")["direct"]


def _nano():
    spec = importlib.util.spec_from_file_location("nano_hub", os.path.join(ROOT, "hub", "nano_hub.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _hub(nano, pc_up, pc_reply=None):
    hub = nano.Hub.__new__(nano.Hub)

    class PC:
        def up(self):
            return pc_up

        def ask(self, text):
            return pc_reply

    class Brain:
        def keys(self):
            return {}
    hub.pc, hub.brain, hub.src, hub.tools, hub.via_pc = PC(), Brain(), "phone", [], False
    return hub


def test_hub_hands_deals_to_the_pc():
    nano = _nano()
    hub = _hub(nano, True, "Best deal is $229 at amazon.ca. Want me to open them on the PC?")
    assert hub._deals_cmd("find me a deal on airpods pro").endswith("open them on the PC?") and hub.via_pc
    assert hub._deals_cmd("what time is it") is None


def test_hub_alone_pings_phone(monkeypatch):
    nano = _nano()
    hub = _hub(nano, False)
    pinged = []
    hub.ping = pinged.append
    monkeypatch.setattr(nano, "online", lambda: True)
    monkeypatch.setattr(nano.deals, "find", lambda item, budget=None: deals.pick(
        [{"title": "AirPods", "store": "amazon.ca", "url": "https://www.amazon.ca/a", "ca": True, "price": 229.0}]))
    out = hub._deals_cmd("find me a deal on airpods pro")
    assert "$229.00 at amazon.ca" in out and "PC is off" in out and "https://www.amazon.ca/a" in pinged[0]
    hub.camera_dev = None
    assert "camera" in hub._deals_cmd("find this")
