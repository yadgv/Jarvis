"""A6 (Dec 3): ignored errors print only with HIKARI_DEBUG=1."""
from quiet import quiet


def test_quiet_prints_only_in_debug(monkeypatch, capsys):
    monkeypatch.delenv("HIKARI_DEBUG", raising=False)
    quiet("hub", OSError("gone"))
    assert capsys.readouterr().out == ""
    monkeypatch.setenv("HIKARI_DEBUG", "1")
    quiet("hub", OSError("gone"))
    assert capsys.readouterr().out.strip() == "[hub] ignored OSError: gone"
