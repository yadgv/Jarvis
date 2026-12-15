"""Hikari acting on his own: hard limits, levels, undo, routine replies, follow-ups, chores (hub/agency.py)."""
import ast
import email
import os
import sys
import time
from datetime import datetime, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "hub"))
import agency  # noqa: E402

NOW = datetime(2026, 12, 9, 10, 0)  # Wednesday


def test_python_38():
    with open(os.path.join(ROOT, "hub", "agency.py")) as f:
        ast.parse(f.read(), feature_version=(3, 8))


def test_hard_limits_block_money_deletes_and_secrets():
    for bad in ("Can you pay the invoice?", "send $40", "buy the tickets", "delete my files",
                "what's your password", "edit config.py", "cancel my subscription", "e-transfer me 20 dollars"):
        assert agency.risky(bad), bad
    for ok in ("Thanks for the notes!", "Does Thursday at 3 work for a call?", "turn off the lights"):
        assert not agency.risky(ok), ok


class Log:
    def __init__(self):
        self.rows = []

    def add(self, kind, text, important=False, now=None, failed=False):
        self.rows.append((kind, text, failed))


def test_guard_levels_caps_and_hook(tmp_path):
    seen = []
    g = agency.Guard(str(tmp_path), on_level=lambda n, prev: seen.append((n, prev)))
    assert g.level() == 2
    assert g.allow("reply", "thanks!")[0]
    assert not g.allow("reply", "pay me")[0]
    for _ in range(agency.CAPS["reply"] - 1):
        assert g.allow("reply", "hi")[0]
    ok, why = g.allow("reply", "hi")
    assert not ok and "limit" in why
    g.set_level(1)
    assert not g.allow("chore", "lights")[0] and g.allow("draft", "x", need=1)[0]
    g.set_level(0)
    assert not g.allow("draft", "x", need=1)[0]
    assert seen == [(1, 2), (0, 1)]


def test_is_person_skips_lists_and_robots():
    person = {"From": "Sam <sam@x.com>"}
    assert agency.is_person(person)
    assert not agency.is_person({"From": "sam@x.com", "List-Id": "<a.b>"})
    assert not agency.is_person({"From": "noreply@shop.com"})
    assert not agency.is_person({"From": "sam@x.com", "Auto-Submitted": "auto-replied"})
    assert not agency.is_person({"From": "sam@x.com", "Precedence": "bulk"})


def test_parse_reply():
    got = agency.parse_reply('ok {"kind": "confirm", "when": "2026-12-10 15:00", "minutes": "45", "reply": "Yes!"}',
                             NOW)
    assert got["kind"] == "confirm" and got["when"] == datetime(2026, 12, 10, 15) and got["minutes"] == 45
    past = agency.parse_reply('{"kind": "confirm", "when": "2026-12-01 15:00", "reply": "Yes"}', NOW)
    assert past["kind"] == "needs_ziad"  # a time we can't use is his call
    assert agency.parse_reply("no json", NOW) is None
    assert agency.parse_reply('{"kind": "launch"}', NOW) is None


def test_build_reply_threads_and_signs():
    h = email.message_from_string("From: Sam <sam@x.com>\nSubject: Notes\nMessage-ID: <1@x>\n\n")
    m = agency.build_reply("me@gmail.com", h, "Thanks Sam!")
    assert m["To"] == "Sam <sam@x.com>" and m["Subject"] == "Re: Notes" and m["In-Reply-To"] == "<1@x>"
    assert "Sent by Hikari" in m.get_content()
    assert "Sent by Hikari" not in agency.build_reply("me@gmail.com", h, "x", sign=False).get_content()


class FakeImap:
    def __init__(self, inbox_headers, sent_to=("sam@x.com",)):
        self.inbox, self.sent_to, self.folder = inbox_headers, sent_to, None

    def login(self, a, p):
        pass

    def logout(self):
        pass

    def select(self, folder, readonly=False):
        self.folder = folder

    def uid(self, cmd, *args):
        if cmd == "search":
            return "OK", [b"1 2" if self.folder == agency.SENT else b""]
        if self.folder == agency.SENT:
            return "OK", [(b"%d (UID %d BODY[HEADER.FIELDS (TO CC)] {10}" % (i + 1, i + 1),
                           ("To: " + a + "\r\n\r\n").encode()) for i, a in enumerate(self.sent_to)]
        return "OK", [(b"1 (UID " + uid.encode() + b" BODY[...] {1}", raw.encode())
                      for uid, raw in self.inbox.items()]


class FakeMailer:
    def __init__(self, imap):
        self._imap, self.drafts, self.sent = imap, [], []

    def creds(self):
        return "me@gmail.com", "pw"

    def imap(self):
        return self._imap

    def draft(self, msg):
        self.drafts.append(msg)

    def send(self, msg):
        self.sent.append(msg)


def _agency(tmp_path, inbox, answer, decide=lambda *a, **k: "send", events=(), sent_to=("sam@x.com",)):
    mailer = FakeMailer(FakeImap(inbox, sent_to))
    added, deleted, pings = [], [], []
    a = agency.Agency(str(tmp_path), Log(), lambda: {}, lambda k, now=None: list(events),
                      lambda k, start, minutes, title, uid=None: added.append((start, minutes, title, uid)),
                      lambda k, uid: deleted.append(uid), pings.append, lambda cmd: "ok", decide=decide,
                      mailer=mailer, groq=lambda *a, **k: answer)
    return a, mailer, added, deleted, pings


SAM = "From: Sam <sam@x.com>\r\nSubject: Call\r\nMessage-ID: <9@x>\r\n\r\n"


def test_routine_reply_waits_then_sends_and_books(tmp_path):
    ans = '{"kind": "confirm", "when": "2026-12-10 15:00", "minutes": 30, "reply": "Thursday at 3 works."}'
    a, mailer, added, deleted, pings = _agency(tmp_path, {"5": SAM}, ans)
    did = a.replier.on_mails([("5", "Sam", "Call", "Does Thursday at 3 work?")], now=NOW)
    assert did == [("Sam", "queued")] and not mailer.sent and "don't send that" in pings[0]
    assert a.replier.tick(now=time.time()) == []  # not yet: his undo window
    assert a.replier.tick(now=time.time() + 3600)
    assert mailer.sent[0]["To"] == "Sam <sam@x.com>" and added[0][0] == datetime(2026, 12, 10, 15)
    assert a.answer("undo that").startswith("Done") and deleted == [added[0][3]]


def test_dont_send_that_cancels(tmp_path):
    a, mailer, *_ = _agency(tmp_path, {"5": SAM}, '{"kind": "thanks", "reply": "Thanks Sam!"}')
    a.replier.on_mails([("5", "Sam", "Call", "thanks!")], now=NOW)
    assert "won't send" in a.answer("don't send that")
    a.replier.tick(now=time.time() + 3600)
    assert not mailer.sent


def test_strangers_lists_risk_busy_and_council_never_send(tmp_path):
    thanks = '{"kind": "thanks", "reply": "Thanks!"}'
    stranger = "From: Bob <bob@y.com>\r\nSubject: Hi\r\n\r\n"
    listy = "From: Sam <sam@x.com>\r\nList-Id: <l>\r\nSubject: News\r\n\r\n"
    a, mailer, *_ = _agency(tmp_path / "a", {"1": stranger, "2": listy}, thanks)
    assert a.replier.on_mails([("1", "Bob", "Hi", "thanks"), ("2", "Sam", "News", "x")], now=NOW) == []

    a, mailer, *_ = _agency(tmp_path / "b", {"5": SAM}, '{"kind": "thanks", "reply": "I will pay you back"}')
    assert a.replier.on_mails([("5", "Sam", "Call", "x")], now=NOW) == [("Sam", "drafted")]
    assert mailer.drafts and "Sent by Hikari" not in mailer.drafts[0].get_content()

    busy = [{"start": datetime(2026, 12, 10, 14), "end": datetime(2026, 12, 10, 16), "all_day": False}]
    ans = '{"kind": "confirm", "when": "2026-12-10 15:00", "reply": "Works."}'
    a, mailer, *_ = _agency(tmp_path / "c", {"5": SAM}, ans, events=busy)
    assert a.replier.on_mails([("5", "Sam", "Call", "3pm?")], now=NOW) == [("Sam", "drafted")]

    a, mailer, *_ = _agency(tmp_path / "d", {"5": SAM}, thanks, decide=lambda *x, **k: "hold")
    assert a.replier.on_mails([("5", "Sam", "Call", "x")], now=NOW) == [("Sam", "drafted")]

    a, mailer, *_ = _agency(tmp_path / "e", {"5": SAM}, thanks)
    a.answer("drafts only")
    assert a.replier.on_mails([("5", "Sam", "Call", "x")], now=NOW) == [("Sam", "drafted")]
    a.answer("stop acting on your own")
    assert a.replier.on_mails([("5", "Sam", "Call", "x")], now=NOW) == []


def test_chores_by_voice(tmp_path):
    ran = []
    g = agency.Guard(str(tmp_path))
    c = agency.Chores(str(tmp_path), g, agency.Ledger(str(tmp_path), Log()), lambda cmd: ran.append(cmd) or "ok")
    assert "every Sunday at 8 PM" in c.answer("every sunday at 8 p m turn off the lights")
    assert "can't" in c.answer("every day at 9 am pay the phone bill")
    assert "turn off the lights" in c.answer("what are your chores")
    sunday = datetime(2026, 12, 13, 20, 5)
    assert c.tick(sunday) == ["turn off the lights"] and c.tick(sunday) == []
    assert c.tick(datetime(2026, 12, 14, 20, 5)) == []  # Monday
    assert "stopped" in c.answer("stop the lights chore") and c.all() == []
    assert agency.parse_chore("every weekday at 7 briefing")["days"] == [0, 1, 2, 3, 4]
    assert agency.parse_chore("every night at 9 lights off")["at"] == "21:00"
    assert agency.parse_chore("every morning i wake up tired") is None  # needs a time
    assert agency.parse_chore("every day at 7:75 lights") is None


def test_undo_leaves_older_than_autonomy_alone(tmp_path):
    a, *_ = _agency(tmp_path, {}, "")
    a.ledger.add("reply", "x", undo={"type": "event", "uid": "u"})
    a.other_last = lambda: time.time() + 10  # autonomy added something newer
    assert a.answer("undo that") is None


def test_what_did_you_do(tmp_path):
    a, *_ = _agency(tmp_path, {}, "")
    assert "Nothing" in a.answer("what did you do on your own")
    a.ledger.add("chore", "Chore 'lights': ok")
    assert "lights" in a.answer("what did you do on your own today")


def test_folded_headers_and_level_drop_and_no_calendar(tmp_path):
    folded = "From: Sam <sam@x.com>\r\nSubject: A very long\r\n subject\r\nMessage-ID: <9@x>\r\n" \
             "References: <1@x>\r\n <2@x>\r\n\r\nthanks!"
    a, mailer, *_ = _agency(tmp_path / "a", {"5": folded}, '{"kind": "thanks", "reply": "Thanks!"}')
    assert a.replier.on_mails([("5", "Sam", "A very long subject", "thanks")], now=NOW) == [("Sam", "queued")]
    assert "\n" not in str(a.replier.queue()[0]["raw"]).split("\n\n")[0].split("References:")[1].split("\n")[0]
    a.answer("drafts only")
    a.replier.tick(now=time.time() + 3600)
    assert not mailer.sent and mailer.drafts and a.replier.queue() == []

    ans = '{"kind": "confirm", "when": "2026-12-10 15:00", "reply": "Works."}'
    mailer = FakeMailer(FakeImap({"5": SAM}))
    b = agency.Agency(str(tmp_path / "b"), Log(), lambda: {}, lambda k, now=None: None, None, None, print,
                      lambda c: "", decide=lambda *x, **k: "send", mailer=mailer, groq=lambda *x, **k: ans)
    assert b.replier.on_mails([("5", "Sam", "Call", "3pm?")], now=NOW) == [("Sam", "drafted")]  # no calendar


def test_dont_send_the_follow_up_never_sends(tmp_path):
    a, *_ = _agency(tmp_path, {}, "")
    assert a.answer("don't send the follow up") is None
    assert "no follow-up" in a.answer("send the follow up")


def test_phone_view_send_now_cancel_undo_and_level(tmp_path):
    ans = '{"kind": "confirm", "when": "2026-12-10 15:00", "minutes": 30, "reply": "Thursday at 3 works."}'
    a, mailer, added, deleted, pings = _agency(tmp_path, {"5": SAM}, ans)
    a.replier.on_mails([("5", "Sam", "Call", "Does Thursday at 3 work?")], now=NOW)
    view = a.phone_view()
    item = view["pending"][0]
    assert view["level"] == 2 and item["due_s"] > 0
    assert not any(r["undo"] for r in view["done"])  # the queued one is handled by Send now / Don't send
    assert "Sending" in a.phone_action({"do": "send", "id": item["id"]})
    assert a.replier.tick() and mailer.sent  # due now
    done = [r for r in a.phone_view()["done"] if r["undo"]]
    assert done and a.phone_action({"do": "undo", "id": done[0]["id"]}).startswith("Done")
    assert deleted == [added[0][3]]
    assert "already" in a.phone_action({"do": "cancel", "id": "nope"})
    assert a.phone_action({"level": 1}) == "Okay: drafts only." and a.guard.level() == 1
    assert "0, 1 or 2" in a.phone_action({"level": 7})
