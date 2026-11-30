"""Fixes from his live test-bench runs on Nov 30."""
import pytest

from brain import llm, local_llm, offline


@pytest.mark.parametrize("text", [
    "Can you brief this article for me?", "Can you breathe this off?", "What's this article about?",
    "Quiz me on what I have up", "Can you pretty up the slideshow?", "I don't like how repetitive it is.",
    "What's due this week on Canvas?", "Quiz me on thermodynamics", "I don't even see a mouse",
])
def test_tool_requests_are_not_easy_for_the_local_model(text):
    assert not local_llm.is_easy(text)


@pytest.mark.parametrize("text", ["Tell me a joke", "How many ounces in a pound", "What is the capital of France?"])
def test_small_talk_still_easy(text):
    assert local_llm.is_easy(text)


def test_open_and_play_is_not_an_app_name():
    assert offline._command(offline._clean("Open YouTube and play never gonna give you up")) is None
    assert offline._command(offline._clean("open brave")) == ("open_app", {"name": "brave"})


@pytest.mark.parametrize("chunks", [
    ["I'm afraid I'm not privy to that, old chap. [Claude]"],
    ["I'm afraid I'm not privy to that, old chap. [Cla", "ude]"],
    ["I'm afraid I'm not privy", " to that, old chap.", " [claude]", ""],
])
def test_trailing_handoff_never_spoken(chunks):
    assert "".join(llm._drop_handoff(iter(chunks))) == "I'm afraid I'm not privy to that, old chap."
