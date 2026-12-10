"""Price watch (like Muse's "monitor prices"): 'tell me when this drops under $200'.

He gives a product page (or the page open in his browser) and a target price.
Every few hours Hikari reads the page's price (shop markup first: JSON-LD,
itemprop, og:price; then the first $ amount) and tells him, on his phone too,
when it's at or under the target, or dropped 5%+ since the last check.
Only reads pages; never buys. Saved in memory/price_watch.json.
"""
import json
import os
import re
import threading
import time

import requests

import config

CHECK_EVERY = 6 * 3600
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36"}
_lock = threading.Lock()
_started = False

_PATTERNS = [
    r'"price"\s*:\s*"?([0-9][0-9,]*\.?[0-9]*)',
    r'itemprop="price"[^>]*content="([0-9][0-9,]*\.?[0-9]*)"',
    r'content="([0-9][0-9,]*\.?[0-9]*)"[^>]*itemprop="price"',
    r'property="(?:og|product):price:amount"[^>]*content="([0-9][0-9,]*\.?[0-9]*)"',
    r'\$\s?([0-9][0-9,]*\.[0-9]{2})',
]


def _path():
    return os.path.join(config.MEMORY_DIR, "price_watch.json")


def _load():
    try:
        with open(_path(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def _save(items):
    with open(_path(), "w", encoding="utf-8") as f:
        json.dump(items, f, indent=1)


def find_price(html):
    """The product's price from a shop page, or None."""
    for pat in _PATTERNS:
        for m in re.finditer(pat, html):
            try:
                value = float(m.group(1).replace(",", ""))
            except ValueError:
                continue
            if value > 0:
                return value
    return None


def _money(text):
    m = re.search(r"([0-9][0-9,]*\.?[0-9]*)", str(text or ""))
    return float(m.group(1).replace(",", "")) if m else None


def _page_url(a):
    url = (a.get("url") or "").strip()
    if not url:
        try:
            from skills import browser_bridge
            url = (browser_bridge.current() or {}).get("url", "")
        except Exception:  # noqa: BLE001
            url = ""
    return url


def _check_one(w):
    r = requests.get(w["url"], headers=UA, timeout=15)
    r.raise_for_status()
    return find_price(r.text)


def watch_price(a):
    url = _page_url(a)
    if not re.match(r"^https?://", url or ""):
        return "Which product page? Give me the link, or open it in the browser first."
    target = _money(a.get("target_price"))
    try:
        price = _check_one({"url": url})
    except Exception as e:  # noqa: BLE001
        return f"I couldn't read that page ({e}). Some shops block assistants."
    if price is None:
        return "I couldn't find a price on that page, sir."
    name = (a.get("name") or "").strip() or re.sub(r"^https?://(www\.)?", "", url).split("/")[0]
    with _lock:
        items = [w for w in _load() if w["url"] != url]
        items.append({"url": url, "name": name, "target": target, "last": price, "start": price,
                      "checked": time.time()})
        _save(items)
    goal = f" I'll tell you when it's ${target:,.2f} or less." if target else " I'll tell you if it drops."
    return f"Watching {name}: it's ${price:,.2f} now.{goal}"


def list_price_watches(a=None):
    items = _load()
    if not items:
        return "No price watches."
    return "\n".join(f"- {w['name']}: ${w['last']:,.2f} now" + (f", target ${w['target']:,.2f}" if w.get("target")
                                                                  else "") for w in items)


def stop_price_watch(a):
    words = (a.get("name_or_url") or "").lower().strip()
    with _lock:
        items = _load()
        keep = [w for w in items if not words or (words not in w["name"].lower() and words not in w["url"].lower())]
        _save(keep)
    gone = len(items) - len(keep)
    return f"Stopped {gone} price watch{'es' if gone != 1 else ''}." if gone else "No price watch matched that."


def _tell(text):
    sent = False
    try:
        import telegram_bot
        sent = telegram_bot.notify(text)
    except Exception as e:  # noqa: BLE001
        print(f"[shopping] phone: {e}")
    if not sent:
        from skills import timers
        timers.announce(text)


def check_all(now=None, fetch=None):
    """Check due watches; returns the alerts sent."""
    now = now or time.time()
    fetch = fetch or _check_one
    alerts = []
    with _lock:
        items = _load()
    for w in items:
        if now - w.get("checked", 0) < CHECK_EVERY:
            continue
        try:
            price = fetch(w)
        except Exception as e:  # noqa: BLE001
            print(f"[shopping] {w['name']}: {e}")
            price = None
        w["checked"] = now
        if price is None:
            continue
        hit = w.get("target") and price <= w["target"] and w["last"] > w["target"]
        drop = price <= w["last"] * 0.95
        if hit or drop:
            alerts.append(f"Price drop, sir: {w['name']} is ${price:,.2f} (was ${w['last']:,.2f}). {w['url']}")
        w["last"] = price
    with _lock:
        fresh = {w["url"]: w for w in items}
        _save([fresh.get(w["url"], w) for w in _load()])
    for text in alerts:
        _tell(text)
    return alerts


def _loop():
    while True:
        try:
            check_all()
        except Exception as e:  # noqa: BLE001
            print(f"[shopping] {e}")
        time.sleep(1800)


def start():
    global _started
    if not _started:
        _started = True
        threading.Thread(target=_loop, daemon=True, name="price-watch").start()


SKILLS = [
    {
        "name": "watch_price",
        "description": ("Watch a product's price and tell him when it drops (to a target, or by 5%+). Give the "
                        "product page link, or leave it out for the page open in his browser. Never buys."),
        "parameters": {
            "type": "object",
            "properties": {
                "url": {"type": "string"},
                "target_price": {"type": "string", "description": "e.g. '199.99'"},
                "name": {"type": "string", "description": "short product name"},
            },
        },
        "run": watch_price,
    },
    {
        "name": "list_price_watches",
        "description": "List the prices he's watching.",
        "parameters": {"type": "object", "properties": {}},
        "run": list_price_watches,
    },
    {
        "name": "stop_price_watch",
        "description": "Stop watching a product's price, by words from its name or link.",
        "parameters": {"type": "object", "properties": {"name_or_url": {"type": "string"}}},
        "run": stop_price_watch,
    },
]
