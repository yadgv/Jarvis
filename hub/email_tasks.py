"""Email Hikari a job (like Muse's own email address), ziad Dec 10.

Forward or write an email to yourself with the subject starting "Hikari" (or
"Nour"), or send it to your plus-address you+hikari@gmail.com, and the hub
treats it as a request: "Hikari: add these dates to my calendar", a forwarded
flyer, "Hikari: research cheap flights to Cairo in July". The answer goes to
Telegram.

Only email from his own address counts, and only if Gmail didn't flag it as
forged (Authentication-Results with spf/dkim/dmarc=fail is refused; mail he
sends himself has no such header or passes). Everything else stays data.
The normal brain answers, so the same hard limits apply (no money, deleting
or keys without asking). Python 3.8, stdlib only."""
import email.utils
import re

import hub_tasks

TRIGGER = re.compile(r"^\s*(?:fwd?:\s*)*(?:hey\s+)?(hikari|nour)\b[\s:,\-]*", re.I)
FORGED = re.compile(r"\b(spf|dkim|dmarc)=(fail|softfail)\b", re.I)


def _addr(value):
    return (email.utils.parseaddr(value or "")[1] or "").lower()


def request_of(msg, me):
    """The request text if this email is a job from him for Hikari, else None."""
    me = (me or "").lower()
    if not me or _addr(msg.get("From")) != me:
        return None
    if FORGED.search(" ".join(msg.get_all("Authentication-Results") or [])):
        return None
    local, _, domain = me.partition("@")
    to = " ".join(msg.get_all("To") or []) + " " + " ".join(msg.get_all("Delivered-To") or [])
    plus = (local + "+hikari@" + domain) in to.lower()
    subject = hub_tasks._dec(msg.get("Subject"))
    m = TRIGGER.match(subject)
    if not (plus or m):
        return None
    subject = subject[m.end():] if m else re.sub(r"^\s*(?:fwd?:\s*)+", "", subject, flags=re.I)
    body = hub_tasks._snippet(msg, 3000)
    text = (subject.strip() + ("\n" + body if body else "")).strip()
    return text or None


class EmailTasks:
    def __init__(self, mailer, answer, ping, log=print, private=None):
        self.mailer, self.answer, self.ping, self.log = mailer, answer, ping, log
        self.private = private or (lambda text: False)

    def on_mails(self, mails):
        """mails: [(uid, sender, subject, snippet)] new from the EmailWatcher. Returns the requests answered."""
        try:
            return self._on_mails(mails)
        except Exception as e:
            self.log("[email-task] failed ({}: {})".format(type(e).__name__, e))
            return []

    def _on_mails(self, mails):
        if not mails:
            return []
        me, pw = self.mailer.creds()
        if not (me and pw):
            return []
        im = self.mailer.imap()
        try:
            import agency
            heads = agency.fetch_headers(im, [m[0] for m in mails])
        finally:
            try:
                im.logout()
            except Exception:
                pass
        done = []
        for uid, _, _, _ in mails:
            msg = heads.get(uid)
            text = request_of(msg, me) if msg is not None else None
            if not text:
                continue
            if self.private(text):  # the Lock-in app: not in the log, and no answer spread over Telegram
                self.log("[email-task] (Lock-in)")
                self.ping("I don't answer that one by email, sir. Open the Lock-in app.")
                done.append(text)
                continue
            self.log("[email-task] {}".format(text[:80]))
            try:
                reply = self.answer(text) or "Done."
            except Exception as e:
                reply = "I couldn't do that one, sir ({}).".format(type(e).__name__)
            self.ping("Re your email \"{}\":\n{}".format(text.split("\n")[0][:80], reply))
            done.append(text)
        return done
