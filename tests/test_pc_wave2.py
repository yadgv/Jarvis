"""Dec 15 PC wave two: quick commands, window layouts, clipboard history, weekly review."""
import random
from datetime import date, datetime

import config
import skills
from brain import offline
from skills import clipboard_tools, layouts, quick_fun, weekly_review


class _Rng(random.Random):
    def __init__(self):
        super().__init__(7)


# ---------- quick commands ----------
def test_coin_and_dice():
    assert quick_fun.parse("flip a coin", _Rng())[1] in ("Heads.", "Tails.")
    said = quick_fun.parse("roll two dice", _Rng())[1]
    assert said.startswith("You rolled") and "in total" in said
    assert "You rolled a" in quick_fun.parse("roll a d20", _Rng())[1]


def test_pick_and_number():
    said = quick_fun.parse("pick pizza or burgers", _Rng())[1]
    assert said in ("I pick pizza.", "I pick burgers.")
    said = quick_fun.parse("choose between red, blue or green", _Rng())[1]
    assert said.split()[-1].rstrip(".") in ("red", "blue", "green")
    n = int(quick_fun.parse("pick a number from 1 to 10", _Rng())[1].rstrip("."))
    assert 1 <= n <= 10


def test_days_until():
    today = date(2026, 12, 15)
    assert quick_fun.parse("how many days until christmas", today=today)[1].startswith("10 days until Christmas")
    assert "New Year's Day" in quick_fun.parse("days till new year", today=today)[1]
    said = quick_fun.parse("how long until march 3rd", today=today)[1]
    assert said.startswith("78 days until Wednesday 3 March")
    assert quick_fun.parse("how many days until my exam", today=today) is None   # unknown: the model decides


def test_offline_routes_quick_commands():
    assert offline._command("flip a coin")[0] == "say"
    assert offline._command("save this layout as study") == ("window_layout", {"action": "save", "name": "study"})
    assert offline._command("restore my coding layout") == ("window_layout", {"action": "restore", "name": "coding"})
    assert offline._command("restore my last session")[1]["name"] == layouts.LAST
    assert offline._command("open my study layout")[0] == "window_layout"   # not open_app


# ---------- layouts ----------
def _w(app, title):
    return {"app": app, "title": title, "rect": [0, 0, 800, 600], "state": "normal", "exe": ""}


def test_layout_match_by_app_and_title():
    saved = [_w("chrome.exe", "Canvas - Thermo"), _w("winword.exe", "Lab report.docx"), _w("spotify.exe", "Spotify")]
    open_now = [_w("winword.exe", "Essay.docx"), _w("winword.exe", "Lab report.docx - Word"),
                _w("chrome.exe", "YouTube")]
    pairs, missing = layouts.match(saved, open_now)
    got = {s["title"]: o["title"] for s, o in pairs}
    assert got["Lab report.docx"] == "Lab report.docx - Word"
    assert got["Canvas - Thermo"] == "YouTube"
    assert [m["app"] for m in missing] == ["spotify.exe"]


def test_layout_save_list_delete():
    assert layouts.clean_name("my Study layout") == "study"
    said = layouts.save_layout("Study", windows=[_w("chrome.exe", "Canvas"), _w("code.exe", "main.py")])
    assert "study layout: 2 windows" in said
    assert "study (2 windows" in layouts.list_layouts()
    assert layouts.delete_layout("study") == "Deleted the study layout."


def test_where_was_i_uses_last_session():
    layouts._save({layouts.LAST: {"saved": "2026-12-15T10:00", "windows": [_w("winword.exe", "Lab report.docx")]}})
    out = layouts.where_was_i()
    assert "Lab report.docx" in out and "last session" in out


# ---------- clipboard history ----------
def test_clipboard_history_skips_secrets_and_finds_link():
    clipboard_tools._history.clear()
    assert clipboard_tools.remember_clip("https://canvas.ontariotechu.ca/courses/1")
    assert clipboard_tools.remember_clip("meet at the library at 3")
    assert not clipboard_tools.remember_clip("Xk9#vT2!pq")          # a password
    assert not clipboard_tools.remember_clip("sk-abcdefghijklmnop1234")   # an API key
    assert clipboard_tools.remember_clip("ziad@example.com")
    assert clipboard_tools.find_clip("the link") == "https://canvas.ontariotechu.ca/courses/1"
    assert clipboard_tools.find_clip(index=2) == "meet at the library at 3"
    assert clipboard_tools.find_clip("library") == "meet at the library at 3"
    listed = clipboard_tools.clipboard_history({"action": "list"})
    assert listed.startswith("Clipboard history") and "Xk9" not in listed
    clipboard_tools.clipboard_history({"action": "clear"})
    assert not clipboard_tools._history


def test_clipboard_history_off(monkeypatch):
    monkeypatch.setattr(config, "CLIPBOARD_HISTORY", False, raising=False)
    assert not clipboard_tools.remember_clip("hello there")


# ---------- weekly review ----------
def test_weekly_usage_counts():
    def events(day):
        if day.day % 2:
            return [("09:00", "asked", "set a timer"), ("09:00", "did", 'set_timer {"seconds": 60}')]
        return []
    out = weekly_review.usage(date(2026, 12, 13), events)
    assert "of 7 days" in out and "timers" in out


def test_weekly_review_due_once_on_sunday(monkeypatch):
    monkeypatch.setattr(config, "WEEKLY_REVIEW", True, raising=False)
    sunday = datetime(2026, 12, 13, 20, 0)
    assert not weekly_review.due(datetime(2026, 12, 12, 20, 0))      # Saturday
    assert not weekly_review.due(datetime(2026, 12, 13, 10, 0))      # Sunday morning
    assert weekly_review.due(sunday)
    monkeypatch.setattr(weekly_review, "gather", lambda: ["Habits: x"])
    monkeypatch.setattr(skills.timers, "announce", lambda t: None)
    weekly_review.send(sunday)
    assert not weekly_review.due(sunday)


# ---------- routing ----------
def test_tools_registered_and_routed():
    names = {s["name"] for s in skills.SKILLS}
    assert {"window_layout", "where_was_i", "clipboard_history", "weekly_review"} <= names
    for said, tool in [("where was I", "where_was_i"), ("copy the link I copied earlier", "clipboard_history"),
                       ("how did my week go", "weekly_review"), ("restore the study layout", "window_layout")]:
        assert any(tool in tools for pat, tools in skills.PC_WORDS if pat.search(said)), said
