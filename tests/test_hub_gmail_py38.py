"""Dec 5: the Nano (Python 3.8) failed every Gmail check with "unexpected keyword argument
'timeout'" because IMAP4_SSL only takes timeout= from 3.9. open_imap works on both."""
import importlib.util
import os
import re
import socket
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "hub"))
import hub_tasks  # noqa: E402


class Sock:
    def __init__(self):
        self.timeout = socket.getdefaulttimeout()

    def settimeout(self, t):
        self.timeout = t


class Imap38:
    """Python 3.8's IMAP4_SSL signature: no timeout."""
    def __init__(self, host, port=993):
        self.host, self.sock = host, Sock()


class Imap39(Imap38):
    def __init__(self, host, port=993, timeout=None):
        super().__init__(host, port)
        self.sock.settimeout(timeout)


def test_open_imap_on_38_and_39():
    for cls in (Imap38, Imap39):
        imap = hub_tasks.open_imap("imap.gmail.com", 20, cls)
        assert imap.sock.timeout == 20
    assert socket.getdefaulttimeout() is None  # the global default is put back


def test_fetch_new_works_with_38_imap():
    class Fake(Imap38):
        def login(self, *a):
            pass

        def select(self, *a, **k):
            pass

        def uid(self, *a):
            return "OK", [b""]

        def logout(self):
            pass
    assert hub_tasks.fetch_new("a@b.c", "pw", set(), imap_cls=Fake) == []


def test_no_imap_timeout_kwarg_left_in_hub():
    for name in os.listdir(os.path.join(ROOT, "hub")):
        if name.endswith(".py"):
            with open(os.path.join(ROOT, "hub", name)) as f:
                src = f.read()
            assert not re.search(r"IMAP4_SSL\([^)]*timeout=", src), name


def test_spotter_budget():
    spec = importlib.util.spec_from_file_location("nano_hub", os.path.join(ROOT, "hub", "nano_hub.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    b = mod.SpotBudget()
    assert all(b.ok(now=i) for i in range(b.LIMIT))
    assert not b.ok(now=10)
    assert b.ok(now=61)  # a minute later it listens again
