"""PC wave 4 (Dec 16): Windows OCR routes, video control, pictures on decks, focus mode + screen time,
smarter app reminders."""
import os
import sys
import types

import pytest

import skills
from skills import browser_bridge, documents, images, modes, screen_time, sight, video


# ---------- Windows OCR: "TypeError: Invalid parameter count" ----------
def _fake_winrt(monkeypatch, raw_fails=True):
    class Line:
        def __init__(self, text):
            self.text, self.words = text, []

    class Result:
        lines = [Line("Hello from OCR")]

    class Engine:
        @staticmethod
        def try_create_from_user_profile_languages():
            return Engine()

        async def recognize_async(self, bitmap):
            assert bitmap == "bitmap"
            return Result()

    class DataWriter:
        def write_bytes(self, data):
            if raw_fails:
                raise TypeError("Invalid parameter count")

        def detach_buffer(self):
            return "buf"

    class SoftwareBitmap:
        @staticmethod
        def create_copy_from_buffer(*a):
            return "bitmap"

    class Crypto:
        @staticmethod
        def create_from_byte_array(data):
            return "buf"

    mods = {
        "winrt": types.ModuleType("winrt"),
        "winrt.windows": types.ModuleType("winrt.windows"),
        "winrt.windows.media": types.ModuleType("winrt.windows.media"),
        "winrt.windows.media.ocr": types.SimpleNamespace(OcrEngine=Engine),
        "winrt.windows.graphics": types.ModuleType("winrt.windows.graphics"),
        "winrt.windows.graphics.imaging": types.SimpleNamespace(
            SoftwareBitmap=SoftwareBitmap, BitmapPixelFormat=types.SimpleNamespace(RGBA8=1),
            BitmapAlphaMode=types.SimpleNamespace(PREMULTIPLIED=1)),
        "winrt.windows.storage": types.ModuleType("winrt.windows.storage"),
        "winrt.windows.storage.streams": types.SimpleNamespace(DataWriter=DataWriter),
        "winrt.windows.security": types.ModuleType("winrt.windows.security"),
        "winrt.windows.security.cryptography": types.SimpleNamespace(CryptographicBuffer=Crypto),
    }
    for k, v in mods.items():
        monkeypatch.setitem(sys.modules, k, v)
    monkeypatch.setitem(sight._ocr_route, "good", None)


def test_ocr_falls_back_when_raw_bytes_are_refused(monkeypatch):
    from PIL import Image
    _fake_winrt(monkeypatch, raw_fails=True)
    assert sight.ocr_image(Image.new("RGB", (20, 10))) == "Hello from OCR"
    assert sight._ocr_route["good"] == "crypto"


def test_ocr_raw_route_still_first_when_it_works(monkeypatch):
    from PIL import Image
    _fake_winrt(monkeypatch, raw_fails=False)
    assert sight.ocr_image(Image.new("RGB", (20, 10))) == "Hello from OCR"
    assert sight._ocr_route["good"] == "raw"


# ---------- video control ----------
def test_loop_the_video_goes_to_the_extension(monkeypatch):
    sent = []
    monkeypatch.setattr(browser_bridge, "video", lambda action, value=None: sent.append((action, value)) or
                        {"ok": True, "loop": True, "playing": True, "title": "Lo-fi beats - YouTube",
                         "time": 65, "duration": 3600, "rate": 1})
    out = video.video_control({"action": "loop"})
    assert sent == [("loop_on", None)] and "Looping is on" in out and "Lo-fi beats" in out
    video.video_control({"action": "skip", "seconds": "30", "direction": "back"})
    video.video_control({"action": "seek", "seconds": "2:15"})
    video.video_control({"action": "speed", "value": "1.5x"})
    assert sent[1:] == [("skip", -30.0), ("seek", 135.0), ("speed", 1.5)]


def test_video_without_extension_is_honest(monkeypatch):
    monkeypatch.setattr(browser_bridge, "video", lambda action, value=None: None)
    monkeypatch.setattr(video, "_desktop_player", lambda action: None)
    out = video.video_control({"action": "loop_on"})
    assert "can't" in out and "don't claim" in out


def test_video_clock_parsing():
    assert video._clock("1:02:03") == 3723 and video._clock("2 minutes 15 seconds") == 135
    assert video._clock("abc") is None


def test_video_and_deck_pictures_are_offered_to_the_model():
    assert "video_control" in skills.pick_tools("loop the video")
    assert "video_control" in skills.pick_tools("skip ahead 30 seconds")
    assert "add_deck_images" in skills.pick_tools("add images to the presentation")


def test_extension_bridge_round_trip(monkeypatch):
    import threading
    import time as _t
    monkeypatch.setattr(browser_bridge, "_last_contact", _t.time())

    def answer():
        want = browser_bridge._wants.get(timeout=2)
        assert want.startswith("video:") and '"loop_on"' in want
        browser_bridge._video.update(ok=True, loop=True)
        browser_bridge._video_ready.set()
    threading.Thread(target=answer, daemon=True).start()
    assert browser_bridge.video("loop_on")["loop"] is True


# ---------- pictures on slides ----------
def _png():
    import io
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGB", (64, 48), "blue").save(b, "PNG")
    return b.getvalue()


def test_add_deck_images_puts_pictures_on_the_slides(monkeypatch, tmp_path):
    pytest.importorskip("pptx")
    from pptx import Presentation
    monkeypatch.setattr(images, "_folder", lambda: str(tmp_path))
    monkeypatch.setattr(images, "draw", lambda prompt, size="square": (_png(), []))
    spec = {"title": "Volcanoes", "sections": [{"heading": "What they are", "bullets": ["Magma", "Vents"]},
                                               {"heading": "Famous ones", "bullets": ["Etna", "Fuji"]}]}
    path = documents.make("slides", spec, folder=str(tmp_path), name="Volcanoes")
    out = documents.add_deck_images({"open": False})
    assert "Added 2 pictures" in out
    deck = Presentation(path)
    pics = [sh for slide in deck.slides for sh in slide.shapes if sh.shape_type == 13]
    assert len(pics) == 2
    assert all(s.get("image") for s in documents.last()["spec"]["sections"])
    assert "already has a picture" in documents.add_deck_images({"open": False})


def test_add_deck_images_failure_is_honest(monkeypatch, tmp_path):
    pytest.importorskip("pptx")
    monkeypatch.setattr(images, "_folder", lambda: str(tmp_path))
    monkeypatch.setattr(images, "draw", lambda prompt, size="square": (None, ["the free picture service is down"]))
    documents.make("slides", {"title": "T", "sections": [{"heading": "A", "bullets": ["b"]}]}, folder=str(tmp_path))
    out = documents.add_deck_images({"open": False})
    assert "couldn't add any pictures" in out and "is down" in out


# ---------- focus mode + screen time ----------
@pytest.fixture
def clean(monkeypatch, tmp_path):
    from brain import memory
    monkeypatch.setattr(memory, "_write", lambda f, d: None)
    monkeypatch.setattr(modes, "_notifications", lambda off, saved=None: {})
    screen_time._cache = None
    screen_time._nudged.clear()
    screen_time._front["name"] = ""
    modes._focus.update(until=0.0, timer=None, saved=None, sites=[])
    modes._focus_offer["at"] = 0.0
    yield
    if modes._focus["timer"]:
        modes._focus["timer"].cancel()
    modes._focus.update(until=0.0, timer=None, saved=None)
    screen_time._session = None


def test_focus_session_reports_what_he_used(clean):
    modes.start_focus({"minutes": 30})
    screen_time.add("VS Code", 1200)
    screen_time.add("YouTube", 180)
    assert "So far: Mostly VS Code (20 minutes)" in modes.focus_status()
    out = modes.stop_focus()
    assert "Mostly VS Code (20 minutes)" in out and "3 minutes on YouTube" in out
    assert screen_time._session is None


def test_focus_nudges_off_discord_and_over_limit_apps(clean):
    modes.start_focus({"minutes": 30})
    assert "Discord" in screen_time.focus_check("Discord")
    assert screen_time.focus_check("Discord") == ""           # not again for 5 minutes
    assert screen_time.focus_check("VS Code") == ""
    screen_time.screen_limit({"app": "Excel", "minutes": 1})
    screen_time.add("Excel", 120)
    assert "past today's limit" in screen_time.focus_check("Excel")


def test_limit_offers_focus_and_yes_starts_it(clean):
    modes.offer_focus(30)
    assert "Focus mode on for 30 minutes" in modes.quick("yes please")
    assert modes.focus_on()
    modes.stop_focus()
    modes.offer_focus(30)
    assert modes.quick("no thanks") == "Okay, no focus mode."
    assert modes.quick("yes") is None                          # the offer was answered


# ---------- smarter app reminders ----------
def test_every_time_reminder_repeats_and_can_be_cancelled(clean):
    assert "Every time you open Steam" in screen_time.app_reminder(
        {"app": "steam", "text": "is your homework done?", "every": True})
    assert screen_time.opened("Steam") == ["is your homework done?"]
    assert screen_time.opened("Steam") == ["is your homework done?"]
    assert "Steam (every time)" in screen_time.list_app_reminders()
    assert "Cancelled 1" in screen_time.list_app_reminders({"cancel": "steam"})
    assert screen_time.list_app_reminders() == "No app reminders set."


def test_reminder_matches_loosely_and_expires(clean, monkeypatch):
    screen_time.app_reminder({"app": "google docs", "text": "finish the essay"})
    assert screen_time.opened("Google Docs") == ["finish the essay"]
    screen_time.app_reminder({"app": "Canvas", "text": "check the quiz", "days": 1})
    assert "already set" in screen_time.app_reminder({"app": "canvas", "text": "Check the quiz"})
    real = screen_time.time.time
    monkeypatch.setattr(screen_time.time, "time", lambda: real() + 2 * 86400)
    assert screen_time.opened("Canvas") == []


def test_reminder_set_while_app_is_open_waits(clean):
    screen_time._front["name"] = "Discord"
    assert "from the next time" in screen_time.app_reminder({"app": "Discord", "text": "message Sam"})


def test_wave4_tools_registered():
    for name in ("video_control", "add_deck_images", "list_app_reminders"):
        assert name in skills._BY_NAME
    assert os.path.exists(os.path.join(os.path.dirname(skills.__file__), "video.py"))
