"""Bills, deadlines and packages from his email (hub/mail_watch.py)."""
import ast
import os
import sys
from datetime import date, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "hub"))
import mail_watch  # noqa: E402
import proactive  # noqa: E402

TODAY = date(2026, 12, 8)


def test_python_38():
    with open(os.path.join(ROOT, "hub", "mail_watch.py")) as f:
        ast.parse(f.read(), feature_version=(3, 8))


def test_dates():
    p = mail_watch.parse_date
    assert p("payment due Dec 15", TODAY) == date(2026, 12, 15)
    assert p("due by January 3rd", TODAY) == date(2027, 1, 3)
    assert p("on 15 Dec 2026", TODAY) == date(2026, 12, 15)
    assert p("due 12/20/2026", TODAY) == date(2026, 12, 20)
    assert p("2026-12-31", TODAY) == date(2026, 12, 31)
    assert p("nothing here", TODAY) is None


def test_extract_kinds():
    e = mail_watch.extract
    bill = e("Rogers <noreply@rogers.com>", "Your Rogers bill is ready", "Amount due $84.20 by Dec 15", TODAY)
    assert bill == {"kind": "bill", "from": "Rogers", "title": "Your Rogers bill is ready", "amount": "84.20",
                    "due": "2026-12-15"}
    pkg = e("Amazon.ca", "Out for delivery: your package", "Arriving today by 8 PM", TODAY)
    assert pkg["kind"] == "package" and pkg["status"] == "out"
    shipped = e("Best Buy", "Your order has shipped", "Arriving Thursday", TODAY)
    assert shipped["status"] == "shipped" and shipped["arriving"] == "thursday"
    dl = e("Service Ontario", "Licence renewal", "Your licence expires on Jan 10, 2027", TODAY)
    assert dl["kind"] == "deadline" and dl["due"] == "2027-01-10"
    assert e("Nike", "50% off sale - free shipping", "Shop now", TODAY) is None
    assert e("Friend", "hey", "want to hang out?", TODAY) is None


class Nudges:
    def __init__(self, tmp):
        self.said = []
        why = proactive.WhyLog(str(tmp))
        self.n = proactive.Nudger(str(tmp), self.said.append, self.said.append, why,
                                  clock=lambda: datetime(2026, 12, 8, 19).timestamp())


def test_watch_flow(tmp_path):
    w = mail_watch.MailWatch(str(tmp_path))
    t = datetime(2026, 12, 8, 10).timestamp()
    mails = [("1", "Rogers", "Your Rogers bill is ready", "Amount due $84.20 by Dec 9"),
             ("2", "Amazon.ca", "Your package was delivered", "Delivered to front door"),
             ("3", "Mom", "dinner", "come over sunday")]
    assert w.on_mails(mails, now=t) == 2
    nd = Nudges(tmp_path)
    w.tick(datetime(2026, 12, 8, 19), nd.n)
    assert "Sir, your package from Amazon.ca is delivered." in nd.said
    assert any("Reminder: the Rogers bill for $84.20, due tomorrow" in s for s in nd.said)
    n = len(nd.said)
    w.tick(datetime(2026, 12, 8, 19, 5), nd.n)
    assert len(nd.said) == n  # once
    assert w.answer("what bills do i have", now=t).startswith("The Rogers bill for $84.20")
    assert "Amazon.ca" in w.answer("where are my packages", now=t)
    assert "crossed off the Rogers bill" in w.answer("i paid the rogers bill", now=t)
    assert w.answer("what bills do i have", now=t).startswith("Nothing due")
    assert w.answer("what's the weather", now=t) is None
    assert mail_watch.MailWatch(str(tmp_path)).items  # saved


def test_newer_email_replaces_package(tmp_path):
    w = mail_watch.MailWatch(str(tmp_path))
    w.on_mails([("1", "UPS", "Your shipment is on its way", "")], now=1000)
    w.on_mails([("2", "UPS", "Out for delivery", "")], now=2000)
    assert [i["status"] for i in w.items] == ["out"]
