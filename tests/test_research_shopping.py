"""Deep research (skills/research.py) and price watch (skills/shopping.py)."""
import json

from skills import research, shopping


def test_research_plans_reads_and_saves(monkeypatch, private_files):
    calls = []

    def fake_complete(system, user, max_tokens=900):
        calls.append(system)
        if "JSON list" in system:
            return '["a query", "b query"]'
        return "SHORT: The Bambu A1 mini is the best pick.\n## Report\nIt is good [1].\n1. https://x.test"

    monkeypatch.setattr(research, "_complete", fake_complete)
    monkeypatch.setattr(research, "_search", lambda q: [(q, "snip", "https://x.test/" + q[0])])
    monkeypatch.setattr(research, "page_text", lambda url, limit=0: "page about " + url)
    out = research.research({"question": "best budget 3D printer", "budget": "under $300"})
    assert out.startswith("The Bambu A1 mini is the best pick.")
    folder = private_files / "Documents" / "Research"
    saved = list(folder.iterdir())
    assert len(saved) == 1 and "## Report" in saved[0].read_text(encoding="utf-8")
    assert "Never buy" in calls[-1]


def test_research_falls_back_to_question(monkeypatch):
    def broken(*a, **k):
        raise RuntimeError("no brain")
    monkeypatch.setattr(research, "_complete", broken)
    assert research._sub_questions("q?", "general") == ["q?"]


def test_find_price_from_markup():
    assert shopping.find_price('<script>{"@type":"Offer","price":"1,299.99"}</script>') == 1299.99
    assert shopping.find_price('<meta itemprop="price" content="45.50">') == 45.5
    assert shopping.find_price("<b>Now $19.99</b>") == 19.99
    assert shopping.find_price("<p>no price</p>") is None


def test_price_watch_alerts_once_on_target(monkeypatch):
    monkeypatch.setattr(shopping, "_check_one", lambda w: 250.0)
    out = shopping.watch_price({"url": "https://shop.test/p", "target_price": "$200", "name": "Printer"})
    assert "$250.00" in out and "$200.00" in out
    told = []
    monkeypatch.setattr(shopping, "_tell", told.append)
    later = 10 ** 10
    assert shopping.check_all(now=later, fetch=lambda w: 249.0) == []
    alerts = shopping.check_all(now=later * 2, fetch=lambda w: 199.0)
    assert len(alerts) == 1 and "199.00" in alerts[0] and told == alerts
    assert json.load(open(shopping._path()))[0]["last"] == 199.0
    assert "Stopped 1" in shopping.stop_price_watch({"name_or_url": "printer"})
