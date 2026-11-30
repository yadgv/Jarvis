"""Quran: read, search and listen (recited by Mishary Alafasy).

"Read Ayat al-Kursi", "what does 2:255 mean", "find the ayah about patience",
"play Surah Al-Kahf", "شغل سورة الملك", "stop the recitation".

Text comes from the free alquran.cloud API (Uthmani Arabic and the Saheeh
International English translation) and is saved once to memory/quran/, so
reading and searching work offline afterwards. Recitation is always a real
reciter's recording (cdn.islamic.network, everyayah.com as backup); the
assistant's own voice never recites. The ayat are always quoted from the
saved text, never written by the AI.
"""
import os
import re
import threading
import webbrowser

import requests

import config

API = "https://api.alquran.cloud/v1/quran/{edition}"
ARABIC_EDITION = "quran-uthmani"
ENGLISH_EDITION = getattr(config, "QURAN_TRANSLATION", "en.sahih")
RECITER = getattr(config, "QURAN_RECITER", "ar.alafasy")
AUDIO_URLS = (
    "https://cdn.islamic.network/quran/audio/128/{reciter}/{number}.mp3",       # number = ayah 1..6236
    "https://everyayah.com/data/Alafasy_128kbps/{surah:03d}{ayah:03d}.mp3",
)
SURAH_PAGE = "https://quran.com/{surah}"
MAX_READ = 20   # ayat returned in one go
MAX_PLAY = 300  # ayat queued in one go

# Well-known passages by name.
PASSAGES = {
    "ayat al kursi": (2, 255, 255), "ayatul kursi": (2, 255, 255), "ayat ul kursi": (2, 255, 255),
    "آية الكرسي": (2, 255, 255), "اية الكرسي": (2, 255, 255),
    "last two ayat of baqarah": (2, 285, 286), "خواتيم البقرة": (2, 285, 286), "اواخر البقرة": (2, 285, 286),
}

_data = None
_lock = threading.Lock()
_stop = threading.Event()
_player = None


# ---------- the text ----------
def _download(edition):
    r = requests.get(API.format(edition=edition), timeout=60)
    r.raise_for_status()
    return r.json()["data"]["surahs"]


def _strip(text):
    """Arabic without diacritics and with one form of alef, for matching."""
    text = re.sub(r"[ؐ-ًؚ-ٰٟۖ-ۭـ]", "", text or "")
    return re.sub(r"[إأآٱ]", "ا", text).replace("ى", "ي").replace("ة", "ه")


def load():
    """[{n, name, en, meaning, ar: [...], tr: [...]}] for all 114 surahs (downloaded once)."""
    global _data
    with _lock:
        if _data is not None:
            return _data
        from brain import memory
        path = os.path.join("quran", "quran.json")
        saved = memory._read(path, None)
        if not (isinstance(saved, list) and len(saved) == 114):
            arabic, english = _download(ARABIC_EDITION), _download(ENGLISH_EDITION)
            saved = []
            for a, e in zip(arabic, english):
                saved.append({"n": a["number"], "name": a["name"], "en": a["englishName"],
                              "meaning": a.get("englishNameTranslation", ""),
                              "ar": [x["text"] for x in a["ayahs"]], "tr": [x["text"] for x in e["ayahs"]]})
            os.makedirs(os.path.dirname(memory._path(path)), exist_ok=True)
            memory._write(path, saved)
        _data = saved
        return _data


def _key(name):
    s = _strip(str(name or "")).lower()
    s = re.sub(r"^(?:surah|surat|sura|سورة|سوره)\s+", "", s.strip())
    s = re.sub(r"^(?:al|an|ar|as|at|ad|adh|az|ash)[\s-]+|^ال", "", s)
    return re.sub(r"[^a-zؠ-ي0-9]", "", s)


def find_surah(name):
    """The surah dict for a number, an English name ("Al-Kahf", "kahf") or an Arabic one ("الكهف")."""
    data = load()
    s = str(name or "").strip()
    if s.isdigit() and 1 <= int(s) <= 114:
        return data[int(s) - 1]
    want = _key(s)
    if not want:
        return None
    for sura in data:
        if want in (_key(sura["en"]), _key(sura["name"]), _key(sura["meaning"])):
            return sura
    for sura in data:   # close enough ("kahaf", "mulk")
        en = _key(sura["en"])
        if len(want) >= 3 and (en.startswith(want) or want.startswith(en)):
            return sura
    return None


def _range(a):
    """(surah dict, first, last) from the tool arguments, or an error string."""
    a = a or {}
    ref = str(a.get("reference") or "").strip()
    if ref:
        low = ref.lower().replace("-", " ")
        for name, (s, x, y) in PASSAGES.items():
            if name in low or name in ref:
                return find_surah(s), x, y
        m = re.match(r"^(\d{1,3})\s*[:.]\s*(\d{1,3})(?:\s*(?:-|to)\s*(\d{1,3}))?$", ref)
        if m:
            sura = find_surah(m.group(1))
            first = int(m.group(2))
            return sura, first, int(m.group(3) or first)
        a = {**a, "surah": a.get("surah") or ref}
    sura = find_surah(a.get("surah"))
    if sura is None:
        return f"I couldn't find a surah called {a.get('surah') or ref!r}."
    count = len(sura["ar"])
    first = int(a.get("from_ayah") or 1)
    last = int(a.get("to_ayah") or (first if a.get("from_ayah") else count))
    return sura, first, last


def _checked(a):
    try:
        got = _range(a)
    except requests.RequestException as e:
        return f"I couldn't download the Quran text yet ({type(e).__name__}); it needs the internet the first time."
    if isinstance(got, str):
        return got
    sura, first, last = got
    if sura is None:
        return "I couldn't find that surah."
    count = len(sura["ar"])
    if not 1 <= first <= count:
        return f"Surah {sura['en']} has {count} ayat."
    return sura, first, max(first, min(last, count))


def quran_read(a):
    got = _checked(a)
    if isinstance(got, str):
        return got
    sura, first, wanted = got
    last = min(wanted, first + MAX_READ - 1)
    lines = [f"Surah {sura['en']} ({sura['name']}), {sura['n']}:{first}" + (f"-{last}" if last > first else "")]
    for i in range(first, last + 1):
        lines.append(f"{sura['n']}:{i} {sura['ar'][i - 1]}\n   {sura['tr'][i - 1]}")
    try:
        import ui_events
        ui_events.emit("info", "\n".join(lines))   # the ayat on screen, in Arabic
    except Exception:
        pass
    more = f" Ayat {last + 1} to {wanted} weren't included yet; offer to go on." if wanted > last else ""
    return ("\n".join(lines) + "\n[These are the exact ayat, shown on his screen. Don't recite the Arabic with "
            "your voice and never reword it as the Quran: say which ayat these are, give the meaning from the "
            "translation (in Arabic if he's speaking Arabic), and offer to play the recitation by Mishary "
            "Alafasy." + more + "]")


def quran_search(a):
    query = " ".join(str((a or {}).get("query") or "").split())
    if not query:
        return "Ask him what to search for."
    try:
        data = load()
    except requests.RequestException as e:
        return f"I couldn't download the Quran text yet ({type(e).__name__}); it needs the internet the first time."
    arabic = bool(re.search(r"[ؠ-ي]", query))
    if arabic:
        words = [_strip(w) for w in query.split() if len(_strip(w)) >= 2]
    else:
        stop = {"the", "a", "an", "of", "about", "and", "in", "on", "to", "is", "ayah", "ayat", "verse",
                "verses", "quran", "find", "where", "which", "that", "what", "says", "with", "for"}
        words = [w[:max(4, len(w) - 2)] for w in re.findall(r"[a-z']+", query.lower()) if w not in stop]
    if not words:
        return "Ask him for a word or two to search for."
    hits = []
    for sura in data:
        texts = [_strip(t) for t in sura["ar"]] if arabic else [t.lower() for t in sura["tr"]]
        for i, t in enumerate(texts):
            score = sum(1 for w in words if w in t)
            if score:
                hits.append((score, sura["n"], i + 1, sura))
    if not hits:
        return f"No ayah matched {query!r}."
    hits.sort(key=lambda h: (-h[0], h[1], h[2]))
    best = hits[:5]
    out = [f"{len(hits)} ayat matched {query!r}; the best:"]
    for _, n, i, sura in best:
        out.append(f"{n}:{i} (Surah {sura['en']}) {sura['ar'][i - 1]}\n   {sura['tr'][i - 1]}")
    return ("\n".join(out) + "\n[Quote only these exact ayat; give the reference and meaning, and offer to read "
            "more or play the recitation.]")


# ---------- the recitation ----------
def _global_number(sura_n, ayah):
    data = load()
    return sum(len(s["ar"]) for s in data[:sura_n - 1]) + ayah


def _fetch_audio(sura_n, ayah):
    """(int16 samples, rate, channels) for one ayah, or None."""
    import miniaudio
    import numpy as np
    for url in AUDIO_URLS:
        try:
            r = requests.get(url.format(reciter=RECITER, number=_global_number(sura_n, ayah),
                                        surah=sura_n, ayah=ayah), timeout=20)
            r.raise_for_status()
            dec = miniaudio.decode(r.content, output_format=miniaudio.SampleFormat.SIGNED16)
            samples = np.frombuffer(dec.samples, dtype=np.int16)
            if dec.nchannels > 1:
                samples = samples.reshape(-1, dec.nchannels)
            return samples, dec.sample_rate
        except Exception as e:
            print(f"[quran] {url.split('/')[2]} failed for {sura_n}:{ayah} ({type(e).__name__})")
    return None


def _recite(sura, first, last):
    import sounddevice as sd
    nxt = None
    for ayah in range(first, last + 1):
        if _stop.is_set():
            return
        clip = nxt if nxt is not None else _fetch_audio(sura["n"], ayah)
        nxt = None
        if clip is None:
            print("[quran] couldn't get the recitation; opening it in the browser")
            webbrowser.open(SURAH_PAGE.format(surah=sura["n"]))
            return
        # fetch the next ayah while this one plays, so there's no gap
        holder = {}
        t = None
        if ayah < last:
            t = threading.Thread(target=lambda: holder.update(c=_fetch_audio(sura["n"], ayah + 1)), daemon=True)
            t.start()
        sd.play(*clip)
        while not _stop.is_set() and sd.get_stream().active:
            _stop.wait(0.1)
        if _stop.is_set():
            sd.stop()
            return
        if t is not None:
            t.join()
            nxt = holder.get("c")


def quran_play(a):
    global _player
    got = _checked(a)
    if isinstance(got, str):
        return got
    sura, first, last = got
    last = min(last, first + MAX_PLAY - 1)
    try:
        import miniaudio  # noqa: F401
    except ImportError:
        webbrowser.open(SURAH_PAGE.format(surah=sura["n"]))
        return (f"Opened Surah {sura['en']} on quran.com in the browser (to play it here, install the "
                f"player: pip install miniaudio).")
    quran_stop()
    _stop.clear()
    _player = threading.Thread(target=_recite, args=(sura, first, last), daemon=True, name="quran")
    _player.start()
    part = f"ayat {first} to {last}" if last > first else f"ayah {first}"
    whole = first == 1 and last == len(sura["ar"])
    return (f"Playing Surah {sura['en']} ({sura['name']}){'' if whole else ', ' + part}, recited by Mishary "
            f"Alafasy. Say just a few words (or nothing) so you don't talk over it.")


def quran_stop(a=None):
    _stop.set()
    if _player is not None and _player.is_alive():
        _player.join(timeout=2)
        return "Stopped the recitation."
    return "Nothing is being recited."


_REF = {"type": "string", "description": "e.g. '2:255', '18:1-10', 'Ayat al-Kursi' or a surah name"}
_SURAH = {"type": "string", "description": "surah number or name in English or Arabic, e.g. 'Al-Kahf', 'الملك', '67'"}
SKILLS = [
    {
        "name": "quran_read",
        "description": "Show and explain ayat of the Quran (exact Arabic text + English meaning): 'read Ayat "
                       "al-Kursi', 'what does 2:255 mean', 'اقرأ سورة الإخلاص'. Give reference or surah (+ayah range).",
        "parameters": {"type": "object", "properties": {
            "reference": _REF, "surah": _SURAH,
            "from_ayah": {"type": "integer"}, "to_ayah": {"type": "integer"}}},
        "run": quran_read,
    },
    {
        "name": "quran_search",
        "description": "Search the Quran for ayat by English meaning or Arabic words: 'the ayah about patience', "
                       "'where does it mention Maryam', 'ابحث عن الصبر'.",
        "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]},
        "run": quran_search,
    },
    {
        "name": "quran_play",
        "description": "Play Quran recitation by Mishary Alafasy: a whole surah or ayat, e.g. 'play Surah "
                       "Al-Mulk', 'recite Ayat al-Kursi', 'شغل سورة الكهف'.",
        "parameters": {"type": "object", "properties": {
            "reference": _REF, "surah": _SURAH,
            "from_ayah": {"type": "integer"}, "to_ayah": {"type": "integer"}}},
        "run": quran_play,
    },
    {
        "name": "quran_stop",
        "description": "Stop the Quran recitation that's playing.",
        "parameters": {"type": "object", "properties": {}},
        "run": quran_stop,
    },
]
