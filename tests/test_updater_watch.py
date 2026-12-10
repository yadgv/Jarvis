"""PC takes new releases while running, but only when he's idle (updater.check_while_running)."""
import updater


def test_no_update_while_busy(monkeypatch):
    monkeypatch.setattr(updater, "_input_idle", lambda: 5.0)
    called = []
    monkeypatch.setattr(updater, "update", lambda s: called.append(1) or "x")
    monkeypatch.setattr(updater.os.path, "isdir", lambda p: True)
    monkeypatch.delenv("HIKARI_NO_UPDATE", raising=False)
    assert updater.check_while_running(path="/nonexistent/x.json") == ""
    assert not called


def test_recent_talk_counts_as_busy(monkeypatch):
    monkeypatch.setattr(updater, "_input_idle", lambda: 10_000.0)
    updater.last_turn[0] = 1000.0
    assert not updater.idle(now=1000.0 + 60)
    assert updater.idle(now=1000.0 + updater.IDLE_FOR + 1)


def test_idle_takes_the_update_and_restarts(monkeypatch, tmp_path):
    monkeypatch.setattr(updater, "_input_idle", lambda: 10_000.0)
    updater.last_turn[0] = 0.0
    monkeypatch.setattr(updater.os.path, "isdir", lambda p: True)
    monkeypatch.delenv("HIKARI_NO_UPDATE", raising=False)
    monkeypatch.setattr(updater, "update", lambda s: "I've updated myself to v9.")
    restarted = []
    monkeypatch.setattr(updater, "restart", lambda: restarted.append(1))
    path = str(tmp_path / "state.json")
    assert updater.check_while_running(path=path) == "I've updated myself to v9."
    assert restarted and updater.load(path)["note"] == "I've updated myself to v9."
