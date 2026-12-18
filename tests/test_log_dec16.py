"""Dec 16 log fixes: deal links to the phone, deal search words, misheard 'lights off'."""
import pytest

import config
import deals
import telegram_bot
from brain import offline
from skills import deal_finder, phone, sight


@pytest.fixture
def tg(monkeypatch, tmp_path):
    sent = []
    monkeypatch.setattr(config, "MEMORY_DIR", str(tmp_path))
    monkeypatch.setattr(telegram_bot, "_token", lambda: "t")
    monkeypatch.setattr(telegram_bot, "_allowed", lambda: {1})
    monkeypatch.setattr(telegram_bot, "notify", lambda text: sent.append(text) or True)
    monkeypatch.setattr(sight, "read", lambda want_code=False: {"title": "ELEE 2530U final exam kit", "url": "",
                                                                 "text": "", "selection": ""})
    return sent


def test_send_them_after_a_deal_search_sends_the_real_links(tg):
    deal_finder._save("usb c charger", [{"store": "amazon.ca", "price": 25.0, "ca": True,
                                         "url": "https://www.amazon.ca/dp/B0REAL"}])
    out = phone.send_to_phone({"text": "https://www.amazon.ca/dp/example1", "what": "link",
                               "request": "Send them to my phone"})
    assert "deal links" in out and "https://www.amazon.ca/dp/B0REAL" in tg[0] and "example" not in tg[0]


def test_no_recent_deals_falls_back_to_the_usual_send(tg):
    out = phone.send_to_phone({"request": "send them to my phone", "what": "link"})
    assert "deal links" not in out


def test_deal_words_drop_the_send_to_phone_part():
    assert deals.wants("Find good deals for usb-c power bricks and send them to my phone") == ("usb c power bricks", False)


@pytest.mark.parametrize("said", ["Let's off.", "lets off", "Late to off"])
def test_misheard_lights_off(said):
    assert offline._command(offline._clean(said)) == ("light", {"action": "off"})
