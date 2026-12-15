"""Dec 9: wider PC and account control, and the permission tiers around it."""
import os

import pytest

import skills
from brain import permissions
from skills import email_reader, icloud_calendar, windows_control as wc


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    permissions._pending.clear()
    monkeypatch.setattr(wc, "IS_WINDOWS", True)
    yield
    permissions._pending.clear()


# ---------- tiers ----------
def test_never_touches_keys_config_or_own_code():
    assert permissions.protected(".env")
    assert permissions.protected(r"C:\Users\z\Downloads\Jarvis\config.py")
    assert permissions.protected("/home/z/.ssh/id_rsa")
    assert permissions.protected(os.path.join(permissions.REPO, "skills", "weather.py"))
    assert permissions.protected(os.path.join(permissions.REPO, "memory", "settings.json"))
    assert not permissions.protected(os.path.join(os.path.expanduser("~"), "Documents", "notes.txt"))
    assert not permissions.protected("documents/school")   # a name his folders resolve, not a cwd path
    out = skills.run("file_action", {"action": "delete", "path": os.path.join(permissions.REPO, ".env")})
    assert out.startswith("Refused")
    assert skills.run("read_file", {"path": "C:/x/brain/safety.py"}).startswith("Refused")


def test_files_skill_refuses_hikaris_own_folder():
    from skills import files
    assert not files.allowed(os.path.join(permissions.REPO, "config.py"))


def test_free_text_tools_may_mention_config():
    assert permissions.never("web_search", {"query": "what is a .env file"}) == ""


def test_ask_tier_needs_yes_in_a_later_turn(monkeypatch):
    calls = []
    monkeypatch.setattr(wc.subprocess, "run", lambda cmd, **k: calls.append(cmd) or
                        type("R", (), {"returncode": 0, "stdout": "", "stderr": ""})())
    args = {"action": "restart", "minutes": 2}  # under 5 min still asks (Dec 15)
    first = skills.run("pc_power", args)
    assert first.startswith("CONFIRM: restart the PC in 2 minutes") and not calls
    # the model can't say yes for him in the same turn
    assert "Not done" in skills.run("pc_power", dict(args, confirmed=True)) and not calls
    assert "pc_power" in skills.pick_tools("yes")
    skills.new_turn()
    assert "restart in 2 minutes" in skills.run("pc_power", dict(args, confirmed=True))
    assert calls == [["shutdown", "/r", "/t", "120"]]
    # a used yes is gone: another restart asks again
    skills.new_turn()
    assert skills.run("pc_power", dict(args, confirmed=True)).startswith("CONFIRM")


def test_changed_arguments_ask_again(monkeypatch):
    monkeypatch.setattr(wc.subprocess, "run", lambda *a, **k: pytest.fail("ran"))
    skills.run("pc_power", {"action": "shut_down"})
    skills.new_turn()
    assert skills.run("pc_power", {"action": "restart", "confirmed": True}).startswith("CONFIRM")


def test_cancel_drops_the_held_action():
    skills.run("empty_recycle_bin", {})
    assert skills.run("empty_recycle_bin", {"cancel": True}).startswith("Cancelled")
    assert "empty_recycle_bin" not in permissions.pending_names()


def test_always_allow_list_skips_the_question(monkeypatch, tmp_path):
    import json
    import config
    monkeypatch.setattr(config, "MEMORY_DIR", str(tmp_path))
    (tmp_path / "permissions.json").write_text(json.dumps({"always_allow": ["wifi_bluetooth"]}))
    monkeypatch.setattr(wc, "_ps", lambda script, timeout=30: "Off")
    assert skills.run("wifi_bluetooth", {"kind": "wifi", "state": "off"}) == "WiFi is off."


def test_safe_calls_run_straight_away(monkeypatch):
    monkeypatch.setattr(wc, "_ps", lambda script, timeout=30: "On")
    assert skills.run("wifi_bluetooth", {"kind": "bluetooth", "state": "on"}) == "Bluetooth is on."
    assert skills.run("pc_power", {"action": "cancel"}).startswith("Cancelled")


def test_ask_tools_get_confirm_flag_and_summary():
    tool = next(s for s in skills.SKILLS if s["name"] == "close_app")
    assert "confirmed" in tool["parameters"]["properties"]
    text = skills.run("my_permissions", {})
    assert "Never" in text and "close_app" in text and "send_email" in text


# ---------- windows ----------
WINS = [{"hwnd": 1, "title": "Inbox - Gmail - Google Chrome", "app": "chrome.exe", "minimized": False},
        {"hwnd": 2, "title": "Essay.docx - Word", "app": "WINWORD.EXE", "minimized": True},
        {"hwnd": 3, "title": "Spotify Premium", "app": "Spotify.exe", "minimized": False}]


def test_find_window_by_app_or_title():
    assert wc.find_window("chrome", WINS)["hwnd"] == 1
    assert wc.find_window("my essay", WINS)["hwnd"] == 2
    assert wc.find_window("spotify", WINS)["hwnd"] == 3
    assert wc.find_window("photoshop", WINS) is None


def test_window_actions(monkeypatch):
    done = []
    monkeypatch.setattr(wc, "_windows", lambda: WINS)
    monkeypatch.setattr(wc, "_focus", lambda w: done.append(("focus", w["hwnd"])))
    monkeypatch.setattr(wc, "_show", lambda w, how: done.append((how, w["hwnd"])))
    monkeypatch.setattr(wc, "_keys", lambda *k: done.append(k))
    monkeypatch.setattr(wc, "_close", lambda w: done.append(("close", w["hwnd"])))
    monkeypatch.setattr(wc.time, "sleep", lambda s: None)
    assert "Switched" in skills.run("window_control", {"action": "focus", "name": "word"})
    skills.run("window_control", {"action": "snap_left", "name": "chrome"})
    assert ("win", "left") in done
    assert skills.run("window_control", {"action": "list"}).startswith("Open windows")
    skills.run("window_control", {"action": "close", "name": "spotify"})  # Dec 15: closing a window is safe
    assert ("close", 3) in done


# ---------- apps ----------
def test_close_app_never_closes_windows_or_hikari(monkeypatch):
    monkeypatch.setattr(wc, "_processes", lambda: [("python.exe", 1), ("Spotify.exe", 2)])
    skills.run("close_app", {"name": "python"})
    skills.new_turn()
    assert "Refused" in skills.run("close_app", {"name": "python", "confirmed": True})


def test_winget_table_parsing():
    out = ("Name           Id                 Version  Source\n"
           "------------------------------------------------\n"
           "VLC media player  VideoLAN.VLC     3.0.21   winget\n"
           "Some Thing     Foo.Bar            1.0      winget\n")
    assert wc.parse_winget_table(out) == [("VLC media player", "VideoLAN.VLC"), ("Some Thing", "Foo.Bar")]
    assert wc._apps_ask({"action": "search", "query": "vlc"}) == ""
    assert "install VideoLAN.VLC" in wc._apps_ask({"action": "install", "id": "VideoLAN.VLC"})
    assert "every app" in wc._apps_ask({"action": "upgrade_all"})


def test_not_windows(monkeypatch):
    monkeypatch.setattr(wc, "IS_WINDOWS", False)
    assert skills.run("window_control", {"action": "list"}) == wc.NOT_WINDOWS


# ---------- Gmail ----------
class FakeImap:
    def __init__(self):
        self.stored, self.expunged = [], False

    def select(self, box, readonly=False):
        return "OK", [b"1"]

    def search(self, charset, *crit):
        return "OK", [b"4 5 6"]

    def fetch(self, num, what):
        return "OK", [(b"x", b"Subject: Your order\r\nFrom: Amazon <a@amazon.ca>\r\n\r\n")]

    def store(self, num, key, value):
        self.stored.append((num, key, value))

    def expunge(self):
        self.expunged = True

    def logout(self):
        pass


@pytest.fixture
def gmail(monkeypatch):
    import config
    monkeypatch.setattr(config, "GMAIL_ADDRESS", "me@gmail.com", raising=False)
    monkeypatch.setattr(config, "GMAIL_APP_PASSWORD", "x", raising=False)
    imap = FakeImap()
    monkeypatch.setattr(email_reader, "_connect", lambda: imap)
    return imap


def test_archive_newest_is_safe(gmail):
    out = skills.run("email_action", {"action": "archive", "search": "from:amazon"})
    assert out.startswith("Archived: 'Your order'")
    assert gmail.stored == [(b"6", "-X-GM-LABELS", "(\\Inbox)")]


def test_trash_and_bulk_ask_first(gmail):
    # Dec 15: bulk mark-read and trashing one email are undoable, so no ask; bulk trash still asks
    assert not skills.run("email_action", {"action": "mark_read", "search": "x", "all": True}).startswith("CONFIRM")
    args = {"action": "trash", "search": "from:amazon", "all": True}
    assert skills.run("email_action", args).startswith("CONFIRM")
    skills.new_turn()
    out = skills.run("email_action", dict(args, confirmed=True))
    assert out.startswith("Moved to trash") and gmail.expunged


def test_send_email_looks_up_then_asks(gmail, monkeypatch):
    monkeypatch.setattr(email_reader, "find_address", lambda n: [("Sam Lee", "sam@x.com")])
    sent = []
    monkeypatch.setattr(email_reader, "_send", sent.append)
    out = skills.run("send_email", {"to": "sam", "subject": "Hi", "body": "See you at 5"})
    assert "sam@x.com" in out and not sent
    args = {"to": "sam@x.com", "subject": "Hi", "body": "See you at 5"}
    assert skills.run("send_email", args).startswith("CONFIRM: send an email to sam@x.com")
    skills.new_turn()
    assert skills.run("send_email", dict(args, confirmed=True)) == "Sent to sam@x.com."
    assert sent and sent[0]["To"] == "sam@x.com"


# ---------- calendar ----------
ICS = ("BEGIN:VCALENDAR\r\nBEGIN:VEVENT\r\nUID:1\r\nDTSTART:20261210T150000Z\r\n"
       "DTEND:20261210T160000Z\r\nSEQUENCE:2\r\nSUMMARY:Dentist\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n")


def test_move_event_keeps_length(monkeypatch):
    import config
    from datetime import datetime, timezone
    monkeypatch.setattr(config, "ICLOUD_USERNAME", "me", raising=False)
    monkeypatch.setattr(config, "ICLOUD_APP_PASSWORD", "pw", raising=False)
    monkeypatch.setattr(icloud_calendar, "list_calendars", lambda: [("Home", "https://c/home/")])
    monkeypatch.setattr(icloud_calendar, "_report_items", lambda url, a, b: [("https://c/home/1.ics", '"e1"', ICS)])
    when = datetime(2026, 12, 10, 15, tzinfo=timezone.utc).astimezone()
    put = {}

    class R:
        status_code = 204

        def raise_for_status(self):
            pass

    def fake_put(url, data=None, headers=None, **k):
        put.update(url=url, data=data.decode(), headers=headers)
        return R()

    monkeypatch.setattr(icloud_calendar.requests, "put", fake_put)
    new = when.replace(hour=(when.hour + 2) % 24)
    out = skills.run("move_calendar_event", {"title": "dentist", "date": when.date().isoformat(),
                                             "new_start": new.strftime("%Y-%m-%dT%H:%M")})
    assert out.startswith("Moved 'Dentist'"), out
    assert put["headers"]["If-Match"] == '"e1"'
    body = put["data"]
    assert body.count("DTSTART") == 1 and "SEQUENCE:3" in body
    start = icloud_calendar._start(body)[0]
    end = icloud_calendar._end(body, start, False)
    assert (end - start).total_seconds() == 3600


def test_move_event_with_invitees_is_left_alone(monkeypatch):
    import config
    monkeypatch.setattr(config, "ICLOUD_USERNAME", "me", raising=False)
    monkeypatch.setattr(config, "ICLOUD_APP_PASSWORD", "pw", raising=False)
    monkeypatch.setattr(icloud_calendar, "list_calendars", lambda: [("Home", "u")])
    ics = ICS.replace("SUMMARY", "ATTENDEE:mailto:a@b.c\r\nSUMMARY")
    monkeypatch.setattr(icloud_calendar, "_report_items", lambda url, a, b: [("h", "", ics)])
    from datetime import datetime, timezone
    day = datetime(2026, 12, 10, 15, tzinfo=timezone.utc).astimezone().date().isoformat()
    assert "invitees" in skills.run("move_calendar_event", {"title": "dentist", "date": day,
                                                            "new_start": "2026-12-11T10:00"})


def test_yes_must_come_from_him(monkeypatch):
    calls = []
    monkeypatch.setattr(wc.subprocess, "run", lambda cmd, **k: calls.append(cmd) or
                        type("R", (), {"returncode": 0, "stdout": "", "stderr": ""})())
    args = {"action": "shut_down"}
    skills.run("pc_power", args)
    skills.new_turn("what's the weather tomorrow")   # not an answer: a job or the model can't approve it
    assert "wasn't a clear yes" in skills.run("pc_power", dict(args, confirmed=True)) and not calls
    skills.new_turn("no, don't")
    assert not calls and "wasn't" in skills.run("pc_power", dict(args, confirmed=True))
    skills.new_turn("yeah go ahead")
    assert "shut down" in skills.run("pc_power", dict(args, confirmed=True)) and calls
    assert permissions.sounds_like_yes("نعم") and not permissions.sounds_like_yes("no thanks")
