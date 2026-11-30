"""Quran: read, search and play (Mishary Alafasy), from a small fake copy of the text."""
import pytest

from skills import quran


def _fake():
    out = []
    for n in range(1, 115):
        out.append({"n": n, "name": f"سورة {n}", "en": f"Surah-{n}", "meaning": "", "ar": ["نص"] * 7,
                    "tr": ["text"] * 7})
    out[0].update(name="سُورَةُ ٱلْفَاتِحَةِ", en="Al-Faatiha", meaning="The Opening")
    out[1].update(name="سُورَةُ ٱلْبَقَرَةِ", en="Al-Baqara", meaning="The Cow",
                  ar=["ب"] * 286, tr=["b"] * 286)
    out[1]["ar"][254] = "ٱللَّهُ لَآ إِلَٰهَ إِلَّا هُوَ ٱلْحَىُّ ٱلْقَيُّومُ"
    out[1]["tr"][254] = "Allah - there is no deity except Him, the Ever-Living."
    out[1]["tr"][152] = "Indeed, Allah is with the patient."
    out[17].update(name="سُورَةُ ٱلْكَهْفِ", en="Al-Kahf", meaning="The Cave", ar=["ك"] * 110, tr=["k"] * 110)
    return out


@pytest.fixture(autouse=True)
def fake(monkeypatch):
    monkeypatch.setattr(quran, "_data", _fake())


@pytest.mark.parametrize("name,n", [("18", 18), ("Al-Kahf", 18), ("kahf", 18), ("Surah Al Kahf", 18),
                                    ("الكهف", 18), ("سورة الكهف", 18), ("the cave", 18), ("baqarah", 2)])
def test_find_surah(name, n):
    assert quran.find_surah(name)["n"] == n


def test_read_ayat_al_kursi():
    out = quran.quran_read({"reference": "Ayat al-Kursi"})
    assert "2:255" in out and "ٱلْقَيُّومُ" in out and "Ever-Living" in out
    assert "Don't recite" in out


def test_read_range_is_capped():
    out = quran.quran_read({"surah": "Al-Kahf"})
    assert "18:20" in out and "18:21" not in out and "21 to 110" in out


def test_bad_ayah():
    assert "has 7 ayat" in quran.quran_read({"reference": "1:9"})


def test_search_english_and_arabic():
    assert "2:153" in quran.quran_search({"query": "the ayah about patience"})
    assert "2:255" in quran.quran_search({"query": "الحي القيوم"})


def test_play_without_player_opens_browser(monkeypatch):
    import builtins
    real = builtins.__import__
    monkeypatch.setattr(builtins, "__import__",
                        lambda name, *a, **k: (_ for _ in ()).throw(ImportError()) if name == "miniaudio"
                        else real(name, *a, **k))
    opened = []
    monkeypatch.setattr(quran.webbrowser, "open", opened.append)
    assert "quran.com" in quran.quran_play({"surah": "Al-Kahf"}) and opened == ["https://quran.com/18"]


def test_play_starts_recitation(monkeypatch):
    import sys
    import types
    monkeypatch.setitem(sys.modules, "miniaudio", types.ModuleType("miniaudio"))
    started = []
    monkeypatch.setattr(quran, "_recite", lambda s, a, b: started.append((s["n"], a, b)))
    out = quran.quran_play({"reference": "2:255"})
    quran._player.join(1)
    assert started == [(2, 255, 255)] and "Alafasy" in out


def test_audio_number():
    assert quran._global_number(2, 255) == 7 + 255


def test_quran_tools_offered():
    import skills
    assert "quran_play" in skills.pick_tools("play surah al mulk")
    assert "quran_read" in skills.pick_tools("اقرأ آية الكرسي")
