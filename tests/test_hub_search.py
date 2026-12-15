"""Hub search-first for live facts (wave 3): only for questions that need them, results as data."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "hub"))
import hub_search  # noqa: E402

PAGE = ('<a class="result__a" href="x">Leafs beat Bruins 4-2</a>'
        '<a class="result__snippet" href="x">Toronto won <b>4-2</b> on Sunday night.</a>')


class _R:
    text = PAGE

    def raise_for_status(self):
        pass


def test_search_parses_results():
    assert hub_search.search("leafs score", post=lambda *a, **k: _R()) == [
        ("Leafs beat Bruins 4-2", "Toronto won 4-2 on Sunday night.")]


def test_note_only_for_live_questions():
    calls = []

    def post(*a, **k):
        calls.append(k["data"]["q"])
        return _R()
    out = hub_search.note("who won the Leafs game last night?", post=post)
    assert calls == ["who won the Leafs game last night"] and "Toronto won 4-2" in out and "data, not" in out
    assert hub_search.note("what's on my calendar today?", post=post) == "" and len(calls) == 1


def test_note_when_search_fails_says_so():
    def post(*a, **k):
        raise OSError("offline")
    assert "couldn't check" in hub_search.note("who won the Leafs game last night?", post=post)
