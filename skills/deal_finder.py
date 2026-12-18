"""Deal finder on the PC: "find me a good deal on AirPods", "find this" (held up to the camera).

Searches Canadian stores for free ([[deals]] core, shared with the hub), sends the best links to his
phone (Telegram), then he's asked whether to open them on the PC; open_deal_links opens them all.
"find this": the webcam picture (PC camera, else the hub's) is named by a free vision model first;
no Claude. Never buys anything. Last results kept in memory/deals_last.json.
"""
import base64
import json
import os
import time
import webbrowser

import config
import deals

OFFER_MINUTES = 5
_offer = {"at": 0.0}
LOOK_SYSTEM = "You identify products in webcam pictures for online shopping. Be short and exact."


def offer_waiting():
    """True for a few minutes after he was asked 'Want me to open them on the PC?'."""
    return time.time() - _offer["at"] < OFFER_MINUTES * 60


def _last_path():
    return os.path.join(config.MEMORY_DIR, "deals_last.json")


def _save(item, picks):
    try:
        with open(_last_path(), "w", encoding="utf-8") as f:
            json.dump({"item": item, "picks": picks}, f, indent=1)
    except OSError as e:
        print(f"[deals] couldn't save: {e}")


def _load():
    try:
        with open(_last_path(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


RECENT_MINUTES = 15


def recent_message():
    """The phone message for the last deal search, if it was in the last RECENT_MINUTES, else ''."""
    try:
        if time.time() - os.path.getmtime(_last_path()) > RECENT_MINUTES * 60:
            return ""
    except OSError:
        return ""
    last = _load()
    picks = [p for p in last.get("picks") or [] if p.get("url")]
    return deals.message(last.get("item", "that"), picks) if picks else ""


def _camera_item():
    """(search words, None) for what he's holding, or (None, why not)."""
    from skills import camera
    pic, where = camera._picture()
    if not pic:
        return None, where
    image = base64.standard_b64encode(pic).decode("ascii")

    def look(q):
        from brain import vision
        return vision.look(image, q, LOOK_SYSTEM)
    item = deals.identify(look)
    if not item:
        return None, "I couldn't tell what that is, sir. Hold it closer with the label facing me, or tell me its name."
    return item, None


def _search(query):
    from skills import research
    return research._search(query)  # DuckDuckGo (ddgs, else the HTML page)


def _phone(text):
    try:
        import telegram_bot
        return telegram_bot.notify(text)
    except Exception as e:  # noqa: BLE001
        print(f"[deals] phone: {e}")
        return False


def find_deals(a=None, search=None, fetch=None):
    a = a or {}
    item = str(a.get("item") or "").strip()
    if a.get("use_camera") or not item:
        item, why = _camera_item()
        if not item:
            return why
    budget = deals.budget_of("under " + str(a.get("budget") or "").replace("under", ""))
    picks = deals.find(item, search=search or _search, fetch=fetch, budget=budget)
    if not picks:
        return deals.spoken(item, picks)
    _save(item, picks)
    sent = _phone(deals.message(item, picks))
    _offer["at"] = time.time()
    where = "Sent the links to your phone." if sent else "Telegram isn't set up, so nothing went to your phone."
    return (f"{deals.spoken(item, picks)} {where} Now ask him in one short sentence: 'Want me to open them on "
            "the PC?' If he says yes, call open_deal_links.")


def open_deal_links(a=None, opener=None):
    opener = opener or webbrowser.open_new_tab
    last = _load()
    urls = [p["url"] for p in last.get("picks") or [] if p.get("url")]
    if not urls:
        return "There are no deals to open yet, sir. Tell me what you're looking for."
    _offer["at"] = 0.0
    for u in urls:
        opener(u)
    return f"Opened {len(urls)} deal{'s' if len(urls) != 1 else ''} for {last.get('item', 'that')} in your browser."


SKILLS = [
    {
        "name": "find_deals",
        "description": (
            "Find the best deals on something he wants to buy (Canadian stores, CAD): 'find me a good deal on X', "
            "'cheapest X', 'where can I buy X', and 'find this' / 'find this online' when he holds it up to the "
            "camera (use_camera=true, leave item empty). Sends the links to his phone; then ask whether to open "
            "them on the PC. Quick; for a full buying guide use deep_research. Never buys."),
        "parameters": {
            "type": "object",
            "properties": {
                "item": {"type": "string", "description": "what to find; empty when he shows it to the camera"},
                "budget": {"type": "string", "description": "e.g. '300'"},
                "use_camera": {"type": "boolean"},
            },
        },
        "run": find_deals,
    },
    {
        "name": "open_deal_links",
        "description": "Open all the links from the last deal search in his browser (after he says yes).",
        "parameters": {"type": "object", "properties": {}},
        "run": open_deal_links,
    },
]
