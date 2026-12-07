"""Emails ranked for speaking (ziad, Dec 7: too long, and not enough on the important ones)."""
import mail_rank


def test_ranks_important_first_and_counts_noise():
    items = [
        {"sender": "Shop", "addr": "news@shop.com", "subject": "50% off sale", "snippet": "deals",
         "headers": {"List-Unsubscribe": "<x>"}},
        {"sender": "GitHub", "addr": "noreply@github.com", "subject": "New sign-in to your account",
         "snippet": "We noticed a new sign-in"},
        {"sender": "Sam", "addr": "sam@x.com", "subject": "pics from saturday", "snippet": "here they are"},
        {"sender": "Prof Lee", "addr": "lee@school.ca", "subject": "Lab 4 due tomorrow", "snippet": "x" * 600},
    ]
    lines = mail_rank.spoken_listing(items)
    assert lines[0].startswith("- [IMPORTANT]") and "GitHub" in lines[0]
    assert "Prof Lee" in lines[1] and "x" * 400 in lines[1] and "x" * 401 not in lines[1]
    assert lines[2].startswith("- [ROUTINE]") and "Sam" in lines[2]
    assert lines[3] == "- [NOISE] 1 promo/newsletter email (from Shop)"
    assert "address" in mail_rank.HOW_TO_SAY


def test_person_asking_or_replying_is_important():
    assert mail_rank.score("Mona mona@x.com", "Dinner Sunday?") == mail_rank.IMPORTANT
    assert mail_rank.score("Mona mona@x.com", "Re: notes") == mail_rank.IMPORTANT
    assert mail_rank.score("Mona mona@x.com", "hi") == mail_rank.ROUTINE
