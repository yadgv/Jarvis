"""Switch between Hikari (English) and Nour (Arabic) when he asks in his own words."""
from brain import language


def set_language(a):
    lang = language.normalize_code((a or {}).get("language"))
    if lang is None:
        return "Say which language: English or Arabic."
    language.set_language(lang)
    return (f"Switched to Arabic: you are now {language.name('ar')}; reply in Arabic." if lang == "ar"
            else f"Switched to English: you are now {language.name('en')}; reply in English.")


SKILLS = [
    {
        "name": "set_language",
        "description": "Switch the language you speak: Arabic (you become Nour) or English (you become Hikari), "
                       "e.g. 'from now on talk to me in Arabic', 'خلينا نتكلم انجليزي'.",
        "parameters": {"type": "object", "properties": {"language": {"type": "string", "enum": ["english", "arabic"]}},
                       "required": ["language"]},
        "run": set_language,
    },
]
