"""C1 (Dec 3): the hub pings systemd's watchdog from its mic loop, and the service file asks for it."""
import importlib.util
import os
import socket

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _nano():
    spec = importlib.util.spec_from_file_location("nano_hub", os.path.join(ROOT, "hub", "nano_hub.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_service_has_watchdog_and_install_never_upgrades():
    with open(os.path.join(ROOT, "hub", "jarvis-hub.service")) as f:
        svc = f.read()
    assert "WatchdogSec=" in svc and "NotifyAccess=main" in svc
    with open(os.path.join(ROOT, "hub", "install_nano.sh")) as f:
        sh = f.read()
    assert "--no-upgrade" in sh and "apt-get upgrade" not in sh and "apt upgrade -" not in sh


@pytest.mark.skipif(not hasattr(socket, "AF_UNIX"), reason="no unix sockets")
def test_watchdog_ping_reaches_systemd(tmp_path, monkeypatch):
    nano = _nano()
    path = str(tmp_path / "notify")
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
    sock.bind(path)
    sock.settimeout(2)
    monkeypatch.setenv("NOTIFY_SOCKET", path)
    nano.watchdog_ping()
    nano.watchdog_ping()  # within 10 s: not sent again
    assert sock.recv(64) == b"WATCHDOG=1"
    sock.setblocking(False)
    with pytest.raises(BlockingIOError):
        sock.recv(64)
    sock.close()
    monkeypatch.delenv("NOTIFY_SOCKET")
    nano.sd_notify("READY=1")  # outside systemd: nothing happens
