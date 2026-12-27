"""Dec 27: found while testing on the real Nanos after a 14 hour network drop."""
import os
import sys

import pytest

sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "hub")]
import hub_tasks  # noqa: E402
import hub_telegram  # noqa: E402
import mute  # noqa: E402

KEYS = {"TELEGRAM_BOT_TOKEN": "123:SECRET", "TELEGRAM_ALLOWED_IDS": "7"}


class Stop(BaseException):
    pass


def test_telegram_outage_is_one_line_without_the_token(monkeypatch):
    tries, logs = [0], []

    def call(token, method, **k):
        tries[0] += 1
        if tries[0] <= 5:
            raise OSError("Max retries exceeded with url: /bot{}/getUpdates".format(token))
        if tries[0] == 7:
            raise Stop
        return []
    monkeypatch.setattr(hub_telegram, "call", call)
    with pytest.raises(Stop):
        hub_telegram.loop(lambda: KEYS, lambda: False, None, logs.append, sleep=lambda s: None)
    assert len(logs) == 3 and "answering your phone" in logs[0]
    assert "OSError" in logs[1] and "working again" in logs[2]
    assert "SECRET" not in " ".join(logs)


def test_are_you_muted_gets_the_truth(tmp_path):
    clock = [100.0]
    m = mute.Mute(str(tmp_path / "muted.json"), clock=lambda: clock[0])
    assert "not muted" in m.handle("Are you muted?")
    m.handle("mute", why="phone")
    assert m.handle("are you muted") == m.handle("Are you listening?") and "I'm muted" in m.handle("are you muted")
    assert m.active()  # asking doesn't change it
    m.handle("mute for 20 minutes")
    clock[0] += 600
    assert "another 10 minutes" in m.handle("is your mic off")
    assert m.handle("are you listening to music") is None and m.handle("is the light on") is None


def test_gmail_is_checked_at_once_when_the_network_is_back_and_the_old_failure_is_dropped(tmp_path, monkeypatch):
    monkeypatch.setattr(hub_tasks, "groq", lambda *a, **k: None)
    log = hub_tasks.ActivityLog(str(tmp_path))
    log.reported(now=1)
    w = hub_tasks.EmailWatcher(str(tmp_path), log, dict, print, lambda t: None)
    up, naps = [False], [0]

    def check():
        if not up[0]:
            raise OSError("down")
    w.check = check

    def sleep(_):
        naps[0] += 1
        if naps[0] == 4:
            up[0] = True
        if naps[0] == 5:
            raise Stop
    with pytest.raises(Stop):
        w.loop(sleep)
    assert [e.get("failed", False) for e in log.since(0)] == [True, False]
    assert hub_tasks.report(log, {}) == "Nothing new since you last asked, sir."
    w.retry()
    w._nap(30)  # returns at once
    assert not w.wake.is_set()
