"""Emailing Hikari a job (hub/email_tasks.py)."""
import ast
import email
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "hub"))
import agency  # noqa: E402
import email_tasks  # noqa: E402

ME = "ziad@gmail.com"


def mail(frm=ME, to=ME, subject="Hikari: research flights to Cairo", body="In July please.", auth=None):
    raw = "From: Ziad <{}>\nTo: {}\nSubject: {}\n".format(frm, to, subject)
    if auth:
        raw += "Authentication-Results: mx.google.com; {}\n".format(auth)
    return email.message_from_string(raw + "Content-Type: text/plain\n\n" + body)


def test_python_38():
    src = open(os.path.join(ROOT, "hub", "email_tasks.py"), encoding="utf-8").read()
    ast.parse(src, feature_version=(3, 8))


def test_only_his_own_trigger_mail_counts():
    assert email_tasks.request_of(mail(), ME) == "research flights to Cairo\nIn July please."
    assert email_tasks.request_of(mail(subject="Fwd: hey Nour, add this"), ME).startswith("add this")
    assert email_tasks.request_of(mail(subject="Party flyer", to="ziad+hikari@gmail.com"), ME).startswith("Party")
    assert email_tasks.request_of(mail(subject="Notes to self"), ME) is None
    assert email_tasks.request_of(mail(frm="evil@x.com"), ME) is None
    assert email_tasks.request_of(mail(auth="spf=fail smtp.mailfrom=gmail.com"), ME) is None
    assert email_tasks.request_of(mail(auth="dkim=pass; spf=pass; dmarc=pass"), ME) is not None


class Mailer:
    def creds(self):
        return ME, "pw"

    def imap(self):
        class Im:
            def logout(self):
                pass
        return Im()


def test_answers_go_to_telegram(monkeypatch):
    monkeypatch.setattr(agency, "fetch_headers", lambda im, uids: {"1": mail(), "2": mail(subject="Hi mom")})
    pings = []
    tasks = email_tasks.EmailTasks(Mailer(), lambda t: "On it: " + t.split("\n")[0], pings.append, log=lambda *a: None)
    assert tasks.on_mails([("1", "", "", ""), ("2", "", "", "")]) == ["research flights to Cairo\nIn July please."]
    assert pings == ['Re your email "research flights to Cairo":\nOn it: research flights to Cairo']


def test_errors_never_escape(monkeypatch):
    def boom(im, uids):
        raise OSError("imap down")
    monkeypatch.setattr(agency, "fetch_headers", boom)
    assert email_tasks.EmailTasks(Mailer(), None, None, log=lambda *a: None).on_mails([("1", "", "", "")]) == []
