"""Two languages, two names: Hikari speaks English, Nour speaks Arabic.

He switches by itself to the language you speak (AUTO_LANGUAGE), or when you
say so ("speak Arabic", "تكلم إنجليزي"). The choice is saved in
memory/language.json so it survives a restart. The voice follows the text,
not the mode: Arabic words are read in Nour's voice, English in Hikari's, so a
translation like "Hello in Arabic is مرحبا" sounds right.
"""
import re

import config

FILE = "language.json"
LANGUAGES = ("en", "ar")
ARABIC_LETTER = re.compile(r"[ؠ-يٱ-ۓۺ-ۿݐ-ݿﭐ-﷿ﹰ-ﻼ]")
LATIN_LETTER = re.compile(r"[A-Za-z]")
_current = None


def _saved():
    try:
        from brain import memory
        data = memory._read(FILE, {})
        lang = data.get("language") if isinstance(data, dict) else None
        return lang if lang in LANGUAGES else None
    except Exception:
        return None


def current() -> str:
    global _current
    if _current is None:
        _current = _saved() or (getattr(config, "LANGUAGE", "en") if getattr(config, "LANGUAGE", "en") in LANGUAGES else "en")
    return _current


def set_language(lang: str, save: bool = True) -> str:
    global _current
    lang = normalize_code(lang)
    if lang is None:
        return current()
    changed = lang != current()
    _current = lang
    if save and changed:
        try:
            from brain import memory
            memory._write(FILE, {"language": lang})
        except Exception:
            pass
    if changed:
        print(f"[language] now {'Arabic (' + name('ar') + ')' if lang == 'ar' else 'English (' + name('en') + ')'}")
    return lang


def normalize_code(lang) -> str:
    s = str(lang or "").strip().lower()
    if s in ("ar", "arabic", "عربي", "العربية", "عربى"):
        return "ar"
    if s in ("en", "english", "إنجليزي", "انجليزي", "الإنجليزية", "انجليزى"):
        return "en"
    return None


def name(lang: str = None) -> str:
    lang = lang or current()
    if lang == "ar":
        return getattr(config, "NAME_AR", "Nour")
    return getattr(config, "NAME_EN", "Hikari")


def detect(text: str):
    """'ar', 'en', or None (no letters at all) from the script the text is written in."""
    ar = len(ARABIC_LETTER.findall(text or ""))
    en = len(LATIN_LETTER.findall(text or ""))
    if not ar and not en:
        return None
    return "ar" if ar >= en else "en"


def is_arabic(text: str) -> bool:
    return detect(text) == "ar"


_AR_NAME = re.compile(r"\b(?:nour|noor|nur)\b|(?:يا\s+)?نور", re.I)
_EN_NAME = re.compile(r"\b(?:hikari|hikary|hekari|jarvis)\b|هيكاري|هكاري", re.I)


def heard(text: str) -> str:
    """Called with what he said: switch to that language if auto-switching is on.
    His name doesn't count as a language ("Nour" is written in English letters),
    except when it's all he said: then the name he called picks it."""
    rest = _EN_NAME.sub(" ", _AR_NAME.sub(" ", text or ""))
    lang = detect(rest)
    if lang is None:
        lang = "ar" if _AR_NAME.search(text or "") else ("en" if _EN_NAME.search(text or "") else None)
    if lang and getattr(config, "AUTO_LANGUAGE", True):
        set_language(lang)
    return current()


# "speak Arabic", "switch to English", "تكلم عربي", "كلمني إنجليزي"
_SWITCH_EN = re.compile(r"^\W*(?:(?:please|can you|could you|now)\s+)*(?:speak|talk|reply|answer|switch|change)\s+"
                        r"(?:to\s+|in\s+)?(arabic|english)(?:\s+mode)?(?:\s+please)?\W*$", re.I)
_SWITCH_AR = re.compile(r"^\W*(?:ممكن\s+)?(?:تكلم|تكلمي|كلمني|احكي|رد|ردي|حول|غير)\s+(?:معي\s+|بال|ل|إلى\s+|الى\s+)?"
                        r"(عربي|العربية|عربى|إنجليزي|انجليزي|الإنجليزية|الانجليزية|انجليزى)\W*$")


def switch_request(text: str):
    """The language he asked for ('ar'/'en') if the whole sentence is a switch request, else None."""
    m = _SWITCH_EN.match(text or "") or _SWITCH_AR.match((text or "").strip())
    if not m:
        return None
    word = m.group(1).lower()
    return "ar" if ("arab" in word or "عرب" in word) else "en"


def prompt_line() -> str:
    """Added to the system prompt every turn."""
    en, ar = name("en"), name("ar")
    base = (f"Your name is {en} when you speak English and {ar} when you speak Arabic; never call yourself "
            f"Jarvis. When he asks for a translation, put the translated words themselves in their own script "
            f"(Arabic letters for Arabic) so each part is read in the right voice. ")
    base += ("When he greets you, greet him back warmly in his language: answer السلام عليكم (or salam) with "
             "وعليكم السلام ورحمة الله, صباح الخير with صباح النور, مساء الخير with مساء النور. If the next "
             "prayer is within the hour, mention it in the greeting. ")
    if current() == "ar":
        return base + (f"Right now you are {ar}: he is speaking Arabic, so reply only in Arabic, in the dialect he "
                       f"uses (simple Modern Standard Arabic if unsure), in Arabic script, without diacritics "
                       f"except where needed. Never write Arabic in Latin letters.")
    return base + f"Right now you are {en}: reply in English."


# ---------- splitting mixed text for the voice ----------
def split_runs(text: str):
    """[(lang, piece), ...] in order: Arabic and English stretches of one
    sentence, so each is spoken in its own voice. Punctuation and numbers
    stay with the stretch they follow."""
    runs = []
    for word in re.findall(r"\S+\s*", text or ""):
        lang = detect(word)
        if lang is None or (runs and runs[-1][0] == lang):
            if runs:
                runs[-1][1] += word
            else:
                runs.append([lang, word])
            continue
        if runs and runs[-1][0] is None:  # leading punctuation joins the first real stretch
            runs[-1] = [lang, runs[-1][1] + word]
        else:
            runs.append([lang, word])
    return [(lang or "en", piece.strip()) for lang, piece in runs if piece.strip()]


def voice_for(text: str) -> str:
    """The Fish Audio voice id for this text: Nour's for Arabic, else the chosen English voice."""
    from brain import settings
    if is_arabic(text):
        voices = getattr(config, "VOICES", {}) or {}
        return voices.get(getattr(config, "ARABIC_VOICE", "nour")) or settings.voice_id()
    return settings.voice_id()
