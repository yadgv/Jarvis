"""Deal finder, shared by PC Hikari and the room hub (Python 3.8, requests only).

"Find me a good deal on AirPods Pro", "find this" (holding it up to the camera): a few free web
searches aimed at Canadian stores (prices in CAD), each shop page read for its price (shop markup
first, else the first $ amount in the page or search snippet), then the best few kept: on topic,
one per store, Canadian stores first, cheapest first, no accessory-priced outliers.
Only reads pages; never buys. The caller sends the links to his phone and offers to open them.
"""
import re
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import unquote, urlparse

HTML_URL = "https://html.duckduckgo.com/html/"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36"}
TOP = 3
MAX_PAGES = 8

# Canadian stores (CAD prices, ship to Courtice ON). Any other .ca site counts too.
CA_STORES = ("amazon.ca", "bestbuy.ca", "walmart.ca", "costco.ca", "canadiancomputers.com", "memoryexpress.com",
             "staples.ca", "canadiantire.ca", "thesource.ca", "newegg.ca", "visions.ca", "londondrugs.com",
             "apple.com/ca", "ebay.ca", "homedepot.ca", "lowes.ca", "sportchek.ca", "indigo.ca", "dell.com/en-ca",
             "lenovo.com/ca", "samsung.com/ca", "redflagdeals.com", "shoppersdrugmart.ca", "gianttiger.com")
# Not shops: skip them.
NOT_SHOPS = ("youtube.com", "reddit.com", "wikipedia.org", "facebook.com", "instagram.com", "tiktok.com",
             "x.com", "twitter.com", "pinterest.", "quora.com", "rtings.com", "cnet.com", "theverge.com")

IDENTIFY_Q = ("He wants to buy what he's holding up. Name it as an online shopping search: brand and model if you "
              "can read or recognize them, else a short plain description (colour, kind). Reply with only the "
              "search words, at most 8 words, no punctuation. If no product is visible, reply NONE.")

_PRICE_MARKUP = [
    r'"price"\s*:\s*"?([0-9][0-9,]*\.?[0-9]*)',
    r'itemprop="price"[^>]*content="([0-9][0-9,]*\.?[0-9]*)"',
    r'content="([0-9][0-9,]*\.?[0-9]*)"[^>]*itemprop="price"',
    r'property="(?:og|product):price:amount"[^>]*content="([0-9][0-9,]*\.?[0-9]*)"',
]
_DOLLARS = re.compile(r'(?:C\$|CA\$|CAD\s?|\$)\s?([0-9]{1,3}(?:,[0-9]{3})*(?:\.[0-9]{2})?|[0-9]+(?:\.[0-9]{2})?)')
_STOP = {"a", "an", "the", "for", "of", "on", "in", "with", "and", "or", "to", "me", "my", "good", "best", "cheap",
         "cheapest", "deal", "deals", "price", "prices", "new", "buy", "canada", "sale"}

# "find me a deal on X", "cheapest X", "where can I buy X", "find this", "find this online for me".
_ASK = re.compile(
    r"\b(?:find|get|look for|search for|hunt for|check)\b(?: me| us)?(?: some| a| the| any)?"
    r"(?: good| great| best| cheap| cheapest| better)? (?:deals?|prices?|sales?|discounts?)\b"
    r"|\b(?:best|cheapest|lowest|good) (?:deals?|prices?)\b"
    r"|\bcheapest (?:place|way|store|price)?\b"
    r"|\bwhere (?:can|could|should) i (?:buy|get|order)\b"
    r"|\bon sale\b"
    r"|\bfind (?:me )?(?:this|that|it|one of these|one of those)\b(?: (?:online|cheaper|for me|for cheap|on sale))?"
    r"|\bshop (?:for|around for)\b")
_NOT = re.compile(r"\bprice (?:watch|alert|drop)s?\b|\bwatch (?:the|this|its) price\b|\bfind (?:this|that|it) "
                  r"(?:file|folder|document|doc|email|song|word|page|tab|window|note|photo|picture|app|place|"
                  r"address|on (?:my|the) (?:pc|computer|screen))\b")
_THIS = re.compile(r"^(?:this|that|it|these|those|one of (?:these|those)|what i'?m holding|this thing|that thing)?$")


def _norm(text):
    t = (text or "").lower().replace("’", "'")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9$.' ]", " ", t)).strip()


def wants(text):
    """(item, use_camera) when he's asking for deals, else None. item is '' when he means the thing he holds."""
    t = _norm(text)
    if not _ASK.search(t) or _NOT.search(t):
        return None
    item = t
    # Dec 16 log: "...and send them to my phone" became part of the search words.
    item = re.sub(r"\b(?:and|then|&)\s+(?:send|text|put|share|open|show)\b.*$", " ", item)
    item = re.sub(r"^(?:hey |ok |okay )?(?:hikari|nour|jarvis)\b,? ?", "", item)
    item = re.sub(r"\b(?:can|could|would) you\b|\bplease\b|\bi want\b|\bi need\b|\bhelp me\b", " ", item)
    item = re.sub(r"\b(?:find|get|look for|search for|hunt for|check|shop (?:around )?for|where (?:can|could|should) "
                  r"i (?:buy|get|order))\b", " ", item)
    item = re.sub(r"\b(?:me|us|some|any|good|great|best|cheap|cheapest|lowest|better|deals?|prices?|sales?|"
                  r"discounts?|place|store|way|online|for cheap|on sale|on|for|to buy|a|an|the|in canada|"
                  r"near me|right now|today)\b", " ", item)
    item = re.sub(r"\b(?:under|below|less than|max|up to|within)\s*\$?\s?[0-9][0-9,.]*(?: dollars| bucks)?", " ", item)
    item = re.sub(r"\s+", " ", item).strip(" .'")
    camera = bool(_THIS.match(item)) or bool(re.search(r"\b(?:holding|showing you|in my hand|on the camera)\b", t))
    if camera:
        item = ""
    return item, camera


def budget_of(text):
    """'under $300' -> 300.0, else None."""
    m = re.search(r"\b(?:under|below|less than|max|up to|within)\s*\$?\s?([0-9][0-9,]*(?:\.[0-9]+)?)", text or "")
    return float(m.group(1).replace(",", "")) if m else None


def identify(look):
    """The product he's holding, as search words, from look(question) -> text or None. None if no product."""
    try:
        said = (look(IDENTIFY_Q) or "").strip()
    except Exception as e:  # noqa: BLE001
        print("[deals] identify failed: {}".format(e))
        return None
    said = re.sub(r"[\"'*`.]", "", said.splitlines()[0] if said else "").strip()
    said = re.sub(r"(?i)^(?:sir,?\s*)|,?\s*sir$", "", said).strip()
    if not said or said.upper().startswith("NONE") or len(said) > 80:
        return None
    return said


def queries(item):
    return ["{} price Canada".format(item), "{} deal sale Canada".format(item),
            "buy {} site:.ca".format(item)]


def search_html(query, post=None):
    """[(title, snippet, url)] from DuckDuckGo's HTML page (no key, works on the hub)."""
    if post is None:
        import requests
        post = requests.post
    r = post(HTML_URL, data={"q": query, "kl": "ca-en"}, headers=UA, timeout=10)
    html = r.text if getattr(r, "ok", True) else ""
    out = []
    clean = lambda s: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s or "")).strip()  # noqa: E731
    for seg in html.split('class="result__a"')[1:]:  # one piece per result: its link, title, then snippet
        m = re.match(r'[^>]*href="([^"]+)"[^>]*>(.*?)</a>', seg, re.S)
        if not m:
            continue
        snip = re.search(r'(?s)class="result__snippet"[^>]*>(.*?)</(?:a|div|td)>', seg)
        u = re.search(r"uddg=([^&]+)", m.group(1))
        out.append((clean(m.group(2)), clean(snip.group(1)) if snip else "", unquote(u.group(1)) if u else m.group(1)))
    return out[:8]


def find_price(text):
    """A price in a shop page (markup first) or a snippet, or None."""
    for pat in _PRICE_MARKUP:
        m = re.search(pat, text or "")
        if m:
            try:
                v = float(m.group(1).replace(",", ""))
                if v > 0:
                    return v
            except ValueError:
                pass
    m = _DOLLARS.search(text or "")
    if m:
        try:
            v = float(m.group(1).replace(",", ""))
            return v if v > 0 else None
        except ValueError:
            return None
    return None


def store_of(url):
    host = (urlparse(url).netloc or "").lower()
    return host[4:] if host.startswith("www.") else host


def canadian(url):
    host, low = store_of(url), (url or "").lower()
    return host.endswith(".ca") or any(s.lower() in host or s.lower() in low for s in CA_STORES)


def _on_topic(item, title):
    words = [w for w in re.findall(r"[a-z0-9]+", (item or "").lower()) if w not in _STOP and len(w) > 1]
    if not words:
        return True
    t = (title or "").lower()
    return sum(1 for w in words if w in t) >= max(1, (len(words) + 1) // 2)


def _fetch_page(url, get=None):
    if get is None:
        import requests
        get = requests.get
    r = get(url, headers=UA, timeout=8)
    return r.text[:600000] if getattr(r, "ok", True) else ""


def find(item, search=None, fetch=None, budget=None, top=TOP):
    """The best few deals: [{"title", "store", "price", "url", "ca"}], cheapest Canadian first."""
    search = search or search_html
    fetch = fetch or _fetch_page
    seen, cands = set(), []
    for q in queries(item):
        try:
            hits = search(q) or []
        except Exception as e:  # noqa: BLE001
            print("[deals] search failed: {}".format(e))
            hits = []
        for title, snip, url in hits:
            if not url.startswith("http") or url in seen or any(n in url for n in NOT_SHOPS):
                continue
            seen.add(url)
            if not _on_topic(item, title + " " + snip):
                continue
            cands.append({"title": title[:90], "store": store_of(url), "url": url, "ca": canadian(url),
                          "price": find_price(snip)})
    cands.sort(key=lambda c: not c["ca"])
    to_read = cands[:MAX_PAGES]

    def read(c):
        try:
            p = find_price(fetch(c["url"]))
            if p:
                c["price"] = p
        except Exception as e:  # noqa: BLE001
            print("[deals] couldn't read {}: {}".format(c["store"], e))
    if to_read:
        with ThreadPoolExecutor(max_workers=min(6, len(to_read))) as pool:
            list(pool.map(read, to_read))
    return pick(cands, budget=budget, top=top)


def pick(cands, budget=None, top=TOP):
    """One per store; drop accessory-cheap outliers (< 35% of the median) and over-budget ones;
    Canadian stores first, then cheapest; links with no price only to fill the list."""
    priced = sorted(c["price"] for c in cands if c.get("price"))
    mid = priced[len(priced) // 2] if priced else 0
    keep, stores = [], set()
    for c in cands:
        p = c.get("price")
        if p and mid and p < mid * 0.35:
            continue
        if p and budget and p > budget * 1.05:
            continue
        keep.append(c)
    keep.sort(key=lambda c: (not c["ca"], c.get("price") is None, c.get("price") or 0))
    out = []
    for c in keep:
        if c["store"] in stores:
            continue
        stores.add(c["store"])
        out.append(c)
        if len(out) >= top:
            break
    return out


def _money(p):
    return "${:,.2f}".format(p) if p else "price on the page"


def message(item, picks):
    """The phone message: one line per deal, link under it."""
    lines = ["Deals for {}:".format(item)]
    for i, c in enumerate(picks, 1):
        lines.append("{}. {} - {}{}\n{}".format(i, c["store"], _money(c.get("price")),
                                                "" if c["ca"] else " (not a Canadian store)", c["url"]))
    lines.append("Prices read from the pages just now; check shipping before buying.")
    return "\n".join(lines)


def spoken(item, picks):
    if not picks:
        return "I couldn't find any good deals on {} just now, sir.".format(item)
    best = picks[0]
    rest = len(picks) - 1
    s = "Best deal on {} I found is {} at {}".format(item, _money(best.get("price")), best["store"])
    return s + (", plus {} more option{}.".format(rest, "s" if rest != 1 else "") if rest else ".")
