"""The council of AIs (council.py, skills/council.py, the hub's Hub.council)."""
import ast
import importlib.util
import json
import os
import random

import council

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_council_is_python_38():
    with open(os.path.join(ROOT, "council.py")) as f:
        ast.parse(f.read(), feature_version=(3, 8))


def test_trigger_and_question():
    for t in ("Hikari, ask the council whether I should buy a Pi 5 or a Jetson",
              "council: bus or bike today?", "let the council decide what I eat tonight",
              "convene the council of AIs on my laptop choice", "put it to the council: Python or Rust"):
        assert council.wants(t), t
    for t in ("what's the weather", "my city council meeting is at 5", "ask Claude about rust"):
        assert not council.wants(t), t
    assert council.question_of("Hikari, ask the council whether I should buy a Pi 5 or a Jetson") == \
        "I should buy a Pi 5 or a Jetson"
    assert council.question_of("council: bus or bike today?") == "bus or bike today?"
    assert council.question_of("ask the council with Claude: Python or Rust for my robot") == \
        "Python or Rust for my robot"
    assert council.question_of("ask the council") == ""
    assert council.wants_claude("ask the council with Claude: x") and not council.wants_claude("ask the council: x")


def test_parsing_and_tally():
    a = "Get the Pi 5.\nCheap and easy.\nPICK: Pi 5\nCONFIDENCE: 80"
    assert council.pick_of(a) == "Pi 5" and council.confidence_of(a) == 80
    assert "PICK" not in council.body_of(a) and "Cheap" in council.body_of(a)
    assert council.ranking_of("blah\nRANKING: B > A > C > B > Z", {"A", "B", "C"}) == ["B", "A", "C"]
    assert council.ranking_of("no ranking here", {"A"}) == []
    assert council.tally(["Pi 5", "the Pi 5", "Jetson Orin", "Raspberry Pi 5"]) == {"Pi 5": 3, "Jetson Orin": 1}


def _member(name, answer, ranking="B > A", calls=None):
    def ask(messages):
        if calls is not None:
            calls.append((name, messages[0]["content"][:20], messages[1]["content"]))
        system = messages[0]["content"]
        if system.startswith("You are reviewing"):
            assert name not in messages[1]["content"]   # anonymous: no model names
            return "Fine.\nRANKING: " + ranking
        if system.startswith("You chair"):
            return "VERDICT: Buy the Pi 5.\nWHY: Cheaper and enough.\nDISSENT: One adviser wants the Jetson for AI."
        return answer
    return {"name": name, "model": name.lower(), "ask": ask}


def test_full_meeting_reviews_votes_and_chairs():
    calls = []
    members = [_member("Groq", "Pi 5, cheap.\nPICK: Pi 5\nCONFIDENCE: 70", calls=calls),
               _member("Gemini", "Pi 5 for sure.\nPICK: Pi 5", calls=calls),
               _member("Mistral", "Jetson, for the GPU.\nPICK: Jetson", calls=calls)]
    r = council.convene("Pi 5 or Jetson?", members, rand=random.Random(1), log=lambda *a: None)
    assert r["verdict"] == "Buy the Pi 5." and r["votes"] == {"Pi 5": 2, "Jetson": 1}
    assert all(m["score"] is not None for m in r["members"])
    reviews = [c for c in calls if c[1].startswith("You are reviewing")]
    assert len(reviews) == 3
    for name, _, text in reviews:   # each reviewer sees only the others' answers
        own = {"Groq": "Pi 5, cheap.", "Gemini": "Pi 5 for sure.", "Mistral": "Jetson, for the GPU."}[name]
        assert own not in text
    assert "2 of 3 picked Pi 5" in r["spoken"] and "But: One adviser" in r["spoken"]
    assert "Groq" in council.detail(r) and "Jetson, for the GPU." in council.detail(r)


def test_failed_member_is_left_out_and_two_skip_review():
    def broken(messages):
        raise RuntimeError("429")
    members = [_member("Groq", "A.\nPICK: A"), {"name": "Bad", "ask": broken}, _member("Gemini", "A too.\nPICK: A")]
    r = council.convene("A or B?", members, log=lambda *a: None)
    assert [m["name"] for m in r["members"]] == ["Groq", "Gemini"]
    assert all(m["score"] is None for m in r["members"])   # 2 answers: no peer review
    assert "All 2 agreed" in r["spoken"]


def test_claude_chairs_only_when_given_and_falls_back():
    used = []

    def claude(messages):
        used.append(1)
        raise RuntimeError("cap reached")
    members = [_member("Groq", "A.\nPICK: A"), _member("Gemini", "B.\nPICK: B"), _member("Mistral", "A.\nPICK: A")]
    r = council.convene("A or B?", members, chair={"name": "Claude", "ask": claude}, log=lambda *a: None)
    assert used and r["chair"] != "Claude" and r["verdict"]
    r = council.convene("A or B?", members, log=lambda *a: None)
    assert r["chair"] in ("Groq", "Gemini", "Mistral")


def test_nobody_answers():
    assert "keys" in council.convene("x y", [])["spoken"]
    r = council.convene("x y", [{"name": "Bad", "ask": lambda m: ""}], log=lambda *a: None)
    assert "busy" in r["spoken"]


def test_members_from_keys_one_per_provider_and_fills_seats():
    ms = council.members_from_keys({"GROQ_API_KEY": "g"})
    assert len(ms) == 3 and ms[0]["model"] == "openai/gpt-oss-120b" and "2nd take" in ms[1]["name"]
    ms = council.members_from_keys({k: "x" for _, k, _, _ in council.TABLE})
    assert len(ms) == council.MAX_MEMBERS and len({m["name"] for m in ms}) == len(ms)
    assert council.members_from_keys({}) == []


def test_member_falls_back_to_next_model(monkeypatch):
    seen = []

    class R:
        def __init__(self, code, text):
            self.status_code, self.text = code, text

        def json(self):
            return {"choices": [{"message": {"content": self.text}}]}

    def post(url, json=None, timeout=None, headers=None):
        seen.append(json["model"])
        return R(429, "busy") if json["model"] == "openai/gpt-oss-120b" else R(200, "<think>x</think>Hi")
    monkeypatch.setattr(council.requests, "post", post)
    ms = council.members_from_keys({"GROQ_API_KEY": "g", "GEMINI_API_KEY": "m", "MISTRAL_API_KEY": "s"})
    assert ms[0]["ask"]([{"role": "user", "content": "x"}]) == "Hi" and seen[:2] == ["openai/gpt-oss-120b",
                                                                                       "qwen/qwen3.8-27b"]


def test_save_keeps_the_newest(tmp_path):
    p = str(tmp_path / "c.jsonl")
    for i in range(5):
        council.save(p, {"question": str(i), "spoken": "x"}, keep=3)
    lines = [json.loads(x) for x in open(p)]
    assert [x["question"] for x in lines] == ["2", "3", "4"] and "spoken" not in lines[0]


def test_pc_routes_council_directly_and_speaks_it(monkeypatch):
    import skills
    plan = skills.route("Hikari, ask the council whether I should bike or bus")
    assert ("ask_council", {"question": "Hikari, ask the council whether I should bike or bus"}) in plan["direct"]
    assert "think_hard" in plan["exclude"]
    from skills import council as sc
    monkeypatch.setattr(sc, "_keys", lambda: {"GROQ_API_KEY": "g"})
    got = {}

    def fake(q, members, chair=None, **k):
        got.update(q=q, chair=chair, n=len(members))
        return {"spoken": "The council of 3 says: bike.", "question": q}
    monkeypatch.setattr(sc.council, "convene", fake)
    out = sc.ask_council({"question": "ask the council: bike or bus today"})
    assert out == council.DONE + " The council of 3 says: bike." and got["q"] == "bike or bus today"
    assert got["chair"] is None and got["n"] == 3
    assert "bike" in sc.last_council({})


def _nano():
    spec = importlib.util.spec_from_file_location("nano_hub", os.path.join(ROOT, "hub", "nano_hub.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_hub_holds_the_council_when_pc_is_off(tmp_path, monkeypatch):
    nano = _nano()
    hub = nano.Hub.__new__(nano.Hub)

    class PC:
        def up(self):
            return False

    class Brain:
        used = {}

        def keys(self):
            return {"GROQ_API_KEY": "g"}
    hub.pc, hub.brain, hub.src, hub.tools = PC(), Brain(), "phone", []
    monkeypatch.setattr(nano, "online", lambda: True)
    monkeypatch.setattr(nano, "COUNCIL_FILE", str(tmp_path / "c.jsonl"))
    monkeypatch.setattr(nano.council, "convene", lambda q, members, chair=None, log=None: {
        "question": q, "members": [{"name": "Groq", "model": "m", "answer": "Bike.", "pick": "bike", "score": 1}],
        "chair": "Groq", "spoken": "The council of 1 says: bike."})
    assert hub.council("council: bike or bus today") == "The council of 1 says: bike."
    assert "Bike." in hub.detail and os.path.exists(str(tmp_path / "c.jsonl"))
    assert hub.council("ask the council") == "What should the council decide, sir?"


# ---------- Dec 8 (2): voting on his behalf, offering the council, more free providers ----------

def _voter(name, pick):
    return {"name": name, "ask": lambda m: "Because.\nPICK: " + pick}


def test_vote_majority_veto_and_unanimous_rule():
    keep2 = [_voter("a", "keep"), _voter("b", "keep"), _voter("c", "unsubscribe")]
    r = council.vote("q", ["unsubscribe", "keep"], keep2, "unsubscribe", log=lambda *a: None)
    assert r["choice"] == "keep" and r["votes"] == {"unsubscribe": 1, "keep": 2}
    # borderline: needs everyone
    r = council.vote("q", ["unsubscribe", "keep"], keep2[1:] + [_voter("d", "unsubscribe")], "keep", need=1.0,
                     log=lambda *a: None)
    assert r["choice"] == "keep"
    allu = [_voter(x, "Unsubscribe.") for x in "abc"]
    assert council.vote("q", ["unsubscribe", "keep"], allu, "keep", need=1.0, log=lambda *a: None)["choice"] == \
        "unsubscribe"
    # too few votes or a tie: the safe default stands
    assert council.vote("q", ["add", "skip"], [_voter("a", "skip")], "add", log=lambda *a: None)["choice"] == "add"
    tie = [_voter("a", "skip"), _voter("b", "add")]
    assert council.vote("q", ["add", "skip"], tie, "add", log=lambda *a: None)["choice"] == "add"


def test_offer_and_yes():
    assert council.offered("Tough call, sir. Want me to ask the council?")
    assert not council.offered("I asked the council yesterday.")
    assert council.is_yes("yeah go ahead") and council.is_yes("Hikari, yes please")
    assert not council.is_yes("no thanks") and not council.is_yes("yes but first tell me the weather in Toronto")


def test_new_free_providers_everywhere():
    import config
    from brain import providers
    import room_hub
    for key in ("NVIDIA_API_KEY", "ZAI_API_KEY", "COHERE_API_KEY"):
        assert key in room_hub.FREE_KEYS and any(k == key for _, k, _, _ in council.TABLE)
        assert any(v[1] == key for v in providers.FREE.values())
    assert {"nvidia", "zai", "cohere"} <= set(config.BRAIN_ORDER)
    nano = _nano()
    assert {"NVIDIA_API_KEY", "ZAI_API_KEY", "COHERE_API_KEY"} <= {k for k, _, _ in nano.FREE}


def test_hub_runs_council_after_its_own_offer(monkeypatch, tmp_path):
    nano = _nano()
    hub = nano.Hub.__new__(nano.Hub)
    asked = []
    monkeypatch.setattr(hub, "council", lambda text: asked.append(text) or "The council says: bike.", raising=False)
    hub._council_offer = ("should I bike or take the bus", nano.time.time())
    hub.tools = []
    for attr in ("why", "mail", "routines", "followups", "nudger", "auto", "calendar", "desk"):
        setattr(hub, attr, None)
    assert hub._answer("yeah go ahead") == "The council says: bike."
    assert asked == ["council: should I bike or take the bus"] and hub._council_offer is None


def test_autonomy_council_vetoes_and_borderline(tmp_path):
    import sys
    sys.path.insert(0, os.path.join(ROOT, "hub"))
    import autonomy
    from datetime import datetime, timedelta
    now = datetime(2026, 12, 7, 7, 0)

    def m(addr, d, seen=False):
        return {"uid": addr + str(d), "addr": addr, "sender": addr.split("@")[0], "subject": "sale", "seen": seen,
                "date": now - timedelta(days=d), "headers": {"List-Unsubscribe": "<mailto:x@shop.com>"}}
    clear = [m("deals@shop.com", d) for d in (1, 5, 9, 14)]
    border = [m("news@mag.com", d, seen=(d == 3)) for d in range(1, 17, 2)]
    assert [c[0] for c in autonomy.candidates(clear + border)] == ["deals@shop.com"]
    assert [c[0] for c in autonomy.candidates(clear + border, borderline=True)] == ["news@mag.com"]

    class Log:
        items = []

        def add(self, kind, text, **k):
            self.items.append((kind, text))
    log = Log()
    decide = autonomy.council_decider(lambda: {}, log, members=lambda: [_voter("a", "keep"), _voter("b", "keep"),
                                                                       _voter("c", "unsubscribe")])
    pc = autonomy.PromoCleaner(str(tmp_path), log, lambda: {}, lambda t: None, decide=decide)
    assert not pc._judged("deals@shop.com", clear[0], 4, False, clear)   # council vetoed
    assert not pc._judged("news@mag.com", border[0], 8, True, border)    # not unanimous
    assert log.items and log.items[0][0] == "council" and "keep (1-2)" in log.items[0][1]
    assert autonomy.PromoCleaner(str(tmp_path), log, lambda: {}, lambda t: None)._judged(
        "deals@shop.com", clear[0], 4, False, clear)                     # no council: old rule
    off = autonomy.council_decider(lambda: {"HUB_COUNCIL_AUTO": "0"}, log, members=lambda: [_voter("a", "keep")] * 3)
    assert off("q", ["unsubscribe", "keep"], "unsubscribe") == "unsubscribe"
