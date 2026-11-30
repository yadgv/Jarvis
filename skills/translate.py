"""English <-> Arabic translator, spoken aloud: "how do you say 'good luck'
in Arabic?", "ترجم لي: where is the library".

Uses the free MyMemory API (no key, a few thousand words a day), so even the
small free brains give a real translation. If it can't be reached, the brain
translates by itself. The reply is spoken with each language in its own
voice (Arabic in Nour's, English in Hikari's)."""
import requests

from brain import language

API = "https://api.mymemory.translated.net/get"


def _target(a, text):
    to = language.normalize_code((a or {}).get("to"))
    if to:
        return to
    return "en" if language.is_arabic(text) else "ar"


def translate(a):
    text = " ".join(str((a or {}).get("text") or "").split())[:450]
    if not text:
        return "Ask him what to translate."
    to = _target(a, text)
    src = "ar" if language.is_arabic(text) else "en"
    if src == to:
        src = "en" if to == "ar" else "ar"
    try:
        r = requests.get(API, params={"q": text, "langpair": f"{src}|{to}"}, timeout=8)
        r.raise_for_status()
        out = ((r.json() or {}).get("responseData") or {}).get("translatedText") or ""
    except Exception as e:
        out, why = "", f"{type(e).__name__}"
    else:
        why = "empty answer"
    out = out.strip()
    if not out or "MYMEMORY WARNING" in out.upper() or out.lower() == text.lower():
        return (f"The translation service didn't answer ({why}). Translate it yourself into "
                f"{'Arabic' if to == 'ar' else 'English'}, writing the translation in its own script.")
    target = "Arabic" if to == "ar" else "English"
    return (f"{target} translation: {out}\n"
            f"Say it briefly in the language he's speaking, with the translation itself in {target} script "
            f"(it's read in the right voice), e.g. \"'{text}' in {target} is: {out}\". If it sounds wrong "
            f"or too literal, give the natural phrasing instead.")


SKILLS = [
    {
        "name": "translate",
        "description": "Translate between English and Arabic and say it aloud: 'how do you say X in Arabic', "
                       "'what does مرحبا mean', 'translate this to English', 'ترجم'. to = arabic or english.",
        "parameters": {"type": "object", "properties": {
            "text": {"type": "string"},
            "to": {"type": "string", "enum": ["arabic", "english"]}}, "required": ["text"]},
        "run": translate,
    },
]
