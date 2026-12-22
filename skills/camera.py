"""The webcam on the PC (or the room hub's, over the LAN): "what's this?", "read this label",
"check my homework", "what am I pointing at?", plus camera on/off, room watch, hand control and
break nudges. The watching itself (motion, presence, wave, sit timer, room watch) is in camera.py.

Pictures: one frame on demand. A free vision model looks first (brain/vision.py: Gemini, GitHub
Models); Claude only if those fail, and only after he says yes (brain/paid.py). Nothing is saved.
On the PC the camera is let go while a video-call app is running (Zoom, Teams, Discord, OBS...),
because Windows lets only one app use a webcam. Settings in memory/camera.json.
"""
import base64
import os
import sys
import tempfile
import time

import camera as cam
import camera_kit
import config

CALL_APPS = ("zoom.exe", "teams.exe", "ms-teams.exe", "discord.exe", "obs64.exe", "obs32.exe", "skype.exe",
             "slack.exe", "webexmta.exe", "facetime.exe", "camera.exe", "windowscamera.exe")
_eye = None
_kit = None
_running = False
_light = {"on": False}
_calls = {"at": 0.0, "busy": False}


def _call_app_running():
    """True while a video-call app is open (checked every 30 s)."""
    if sys.platform != "win32":
        return False
    now = time.time()
    if now - _calls["at"] >= 30:
        _calls["at"] = now
        try:
            import psutil
            names = {(p.info.get("name") or "").lower() for p in psutil.process_iter(["name"])}
            _calls["busy"] = any(a in names for a in getattr(config, "CAMERA_CALL_APPS", CALL_APPS))
        except Exception:
            _calls["busy"] = False
    return _calls["busy"]


def _say(text):
    from skills import timers
    timers.announce(text)


def _wave(reason=""):
    """Hand control (open hand held still, only when on): stop talking if Hikari is; else pause/play media."""
    print(f"[camera] hand control: {reason}")
    try:
        from audio import tts
        if getattr(tts, "_now_playing", None):
            tts.stop()
            print("[camera] wave: stopped talking")
            return
    except Exception:
        pass
    try:
        from skills import pc_control
        if pc_control.IS_WINDOWS:
            pc_control._press("play_pause")
            print("[camera] wave: play/pause")
    except Exception as e:
        print(f"[camera] wave: {e}")


def _nudge(minutes):
    _say(f"Sir, you've been at the desk for {minutes} minutes. Stand up and stretch for a couple of minutes?")


def _alert(picture, why):
    from skills import phone
    try:
        import telegram_bot
        if picture:
            fd, path = tempfile.mkstemp(suffix=".jpg")
            try:
                with os.fdopen(fd, "wb") as f:
                    f.write(picture)
                if telegram_bot.send_file(path, why):
                    return
            finally:
                try:
                    os.remove(path)  # the snapshot isn't kept on the PC
                except OSError:
                    pass
        phone.notify(why)
    except Exception as e:
        print(f"[camera] room watch alert failed: {e}")


def _game_on():
    try:
        from skills import modes
        return modes.game_on()  # no break nudges mid-game (game mode is only ever on because he said so)
    except Exception:
        return False


def eye():
    global _eye, _kit
    if _eye is None:
        _eye = cam.Eye(config.MEMORY_DIR, device=getattr(config, "CAMERA_INDEX", 0), log=print,
                       on_wave=_wave, on_nudge=_nudge, on_alert=_alert, busy=_game_on, paused=_call_app_running)
        home = os.path.expanduser("~")
        _kit = camera_kit.Kit(config.MEMORY_DIR, _eye, log=print, say=_say, alert=_alert, looker=_free_look,
                              picture=_picture, lights=_lights, action=_gesture_action, deals=_deals,
                              send_link=_send_link, scans=os.path.join(home, "Documents", "Hikari Scans"),
                              timelapses=os.path.join(home, "Videos", "Hikari Timelapses"))
    return _eye


def kit():
    eye()
    return _kit


# --- camera wave 2 hooks (camera_kit.py) ---
def _free_look(picture, question):
    """Free vision only (Gemini, GitHub Models): wave-2 jobs never ask for Claude."""
    from brain import vision
    return vision.look(base64.standard_b64encode(picture).decode("ascii"), question, cam.LOOK_SYSTEM)


def _lights(on):
    """Auto lights (True) or the 'lights' gesture (None = flip)."""
    import govee
    on = (not _light["on"]) if on is None else bool(on)
    _light["on"] = on
    return govee.control("on" if on else "off")


def _gesture_action(act):
    """A gesture shortcut: media keys and 'stop talking' here; yes/no and 'say:...' run as if he said them."""
    if act == "stop_talking":
        from audio import tts
        tts.stop()
        return True
    if act in ("play_pause", "next", "previous", "volume_up", "volume_down"):
        from skills import pc_control
        if pc_control.IS_WINDOWS:
            pc_control._press(act, 5 if act.startswith("volume") else 1)
            return True
        return False
    words = act[4:] if act.startswith("say:") else act if act in ("yes", "no") else None
    main = sys.modules.get("__main__")
    if words and hasattr(main, "respond"):
        main.respond(words)
        return True
    return False


def _deals(item):
    from skills import deal_finder
    return deal_finder.find_deals({"item": item})


def _send_link(url):
    from skills import phone
    phone.notify("Link from the QR code: " + url)


def start():
    """Start watching (presence, wave, break nudges, room watch) if OpenCV is installed and it's not turned off."""
    global _running
    if _running or not getattr(config, "CAMERA_ON", True) or cam.cv2 is None:
        return
    _running = True
    eye().start()


def recently_seen(seconds) -> bool:
    """The camera saw someone at the desk within this many seconds (False if there's no camera)."""
    return bool(_eye and _eye.ready() and _eye.seen_within(seconds))


def _picture():
    """(JPEG bytes, where from) from this PC's camera, else the room hub's, else (None, why not)."""
    e = eye()
    if not e.is_on():
        return None, "The camera is off, sir. Say 'camera on' first."
    pic = e.snapshot() if cam.cv2 is not None else None
    if pic:
        return pic, "pc"
    try:
        import room_hub
        pic = room_hub.hub_snapshot()
    except Exception:
        pic = None
    if pic:
        return pic, "hub"
    if cam.cv2 is None:
        return None, "I can't see: OpenCV isn't installed on the PC (pip install opencv-python-headless) " \
                     "and the room hub's camera didn't answer."
    return None, "I can't find a camera, sir. Is it plugged in, or is another app using it?"


def _hub(words):
    """The room hub's camera doing it (or None), for when this PC's own can't see."""
    try:
        import room_hub
        return room_hub.hub_camera(words)
    except Exception:
        return None


def look_with_camera(a=None):
    a = a or {}
    kind = (a.get("kind") or "look").lower()
    kind = kind if kind in cam.QUESTIONS else "look"
    question = (a.get("question") or "").strip()
    q = cam.QUESTIONS[kind] + (f" His question: {question}" if question else "")
    pic, where = _picture()
    if not pic:
        return where
    image = base64.standard_b64encode(pic).decode("ascii")
    try:
        from brain import vision
        free = vision.look(image, q, cam.LOOK_SYSTEM)
    except Exception as e:
        print(f"[camera] free vision failed: {e}")
        free = None
    if free:
        return free
    from skills import screen
    try:  # Claude: raises PaidNeeded until he says yes
        r = screen.create(model=config.SCREEN_MODEL, max_tokens=1024, system=cam.LOOK_SYSTEM, messages=[
            {"role": "user", "content": [
                {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": image}},
                {"type": "text", "text": q}]}])
    except Exception as e:
        from brain import backup, paid
        if isinstance(e, paid.PaidNeeded):
            raise
        if backup.claude_unavailable(e):
            return backup.NEEDS_CLAUDE
        return f"I couldn't get a look at it: {e}"
    text = " ".join(b.text for b in r.content if b.type == "text").strip()
    return text or "I couldn't make it out, sir. Hold it a bit closer and steadier?"


def camera_settings(a=None):
    global _running
    a = a or {}
    e = eye()
    what = (a.get("action") or "status").lower()
    if what in ("on", "off"):
        reply = e.turn(what == "on")
        if what == "on" and cam.cv2 is not None and not _running:
            _running = True
            e.start()
        return reply
    if what in ("watch_on", "watch_away"):
        return e.set_watch("away")
    if what == "watch_always":
        return e.set_watch("always")
    if what == "watch_off":
        return e.set_watch("off")
    if what in ("wave_on", "wave_off"):
        return e.set_wave(what == "wave_on")
    if what in ("preview_on", "preview_off"):
        return ("The live view is on the room hub's phone page: open it, tap camera, and switch the preview on "
                "there. Nothing is recorded.")
    if what == "show":
        return show_camera()
    if what == "nudge":
        return e.set_nudge(a.get("minutes", 50))
    if e.ready():
        return e.status()
    room = _hub("camera health")  # the room camera is the one he usually means (Dec 21: he got the PC's, "stuck")
    here = e.status() if cam.cv2 is not None else "There's no camera on the PC (OpenCV isn't installed)."
    return f"Room camera: {room} PC camera: {here}" if room else here


def show_camera():
    """'Show me the camera': one picture to his phone (Telegram); nothing kept on the PC."""
    pic, where = _picture()
    if not pic:
        return where
    _alert(pic, "What the camera sees now")
    return "Sent what the camera sees to your phone, sir."


def camera_more(a=None):
    """Camera wave 2, by his own words (camera_kit.command parses them)."""
    a = a or {}
    words = str(a.get("request") or "").strip()
    k = kit()
    if words and eye().is_on() and not eye().ready() and camera_kit.command(words):
        if camera_kit.command(words)[0] == "health":
            return camera_settings({"action": "status"})
        reply = _hub(words)
        if reply:
            return reply
    reply = k.handle(words) if words else None
    if reply:
        return reply
    return ("I didn't catch which camera job that was. I can: find things ('where are my keys?'), scan a page or "
            "whiteboard, scan a QR code or barcode, pick a colour, gesture shortcuts, posture and eye breaks, a desk "
            "timeline, timelapse, package watch, auto lights, privacy mode, camera health, hand tracking, and look "
            "at a recipe, plant, pet, desk, bag, drawing, food, book or outfit.")


SKILLS = [
    {"name": "look_with_camera", "description": (
        "Look through the webcam at something he's holding up or pointing at: 'what's this?', 'what am I "
        "holding?', 'read this label', 'what does this box say?', 'what am I pointing at?', 'check/explain my "
        "homework/worksheet'. kind: look, read, point or homework. Free vision first; nothing is saved."),
     "parameters": {"type": "object", "properties": {
         "kind": {"type": "string", "enum": ["look", "read", "point", "homework"]},
         "question": {"type": "string", "description": "his exact question, if he asked something specific"}}},
     "run": look_with_camera},
    {"name": "camera_settings", "description": (
        "The webcam's switches: camera on/off (off lets go of it, light off), room/door watch (a snapshot to his "
        "phone when someone shows up while he's out; watch_always = any time), hand control on/off (hold an "
        "open hand up to mute/pause; off by default), break nudges after N minutes at the desk (minutes 0 = off), show = send what the camera sees to his phone ('show me the camera'), preview_on/off = live view on the "
        "hub's phone page, or status ('is the camera on?')."),
     "parameters": {"type": "object", "properties": {
         "action": {"type": "string", "enum": ["status", "on", "off", "watch_on", "watch_always", "watch_off",
                                               "wave_on", "wave_off", "nudge", "show",
                                               "preview_on", "preview_off"]},
         "minutes": {"type": "integer"}}, "required": ["action"]},
     "run": camera_settings},
    {"name": "camera_more", "description": (
        "More webcam jobs; pass his exact words as request. Where did I leave my keys/wallet/AirPods (last-seen "
        "log), remember what's on my desk, item memory on/off, scan this page/whiteboard into a note, scan a QR "
        "code or barcode (link to phone, product deals), what colour is this, how bright is it, gesture shortcuts "
        "on/off and 'map thumbs up to next song', posture nudges, eye breaks (20-20-20), desk timeline ('how long "
        "was I at my desk today?'), start/stop a timelapse, package watch, auto lights, privacy mode for N minutes, "
        "camera health, hand tracking for the projector, read this recipe, how's my plant, check on my cat, is my "
        "desk clean, is my bag packed, what did I draw, count these, translate this, calories in this, what book "
        "is this, how do I look, describe the room, can you see my phone."),
     "parameters": {"type": "object", "properties": {
         "request": {"type": "string", "description": "his words, as he said them"}}, "required": ["request"]},
     "run": camera_more},
]
