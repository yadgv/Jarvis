"""Dec 15 log fixes: fake action claims, 'Pc off' routing, Fish reset retry."""
from brain import llm
import skills


def test_claims_with_lead_in_are_caught():
    for s in ("Got it—pausing the video now.", "Pausing now.", "Right, pausing now—there.", "Shutting down now."):
        assert llm._unbacked(s, []), s


def test_normal_lines_not_claims():
    for s in ("It's 5 PM.", "Want me to pause it now?", "Sure, the weather is sunny."):
        assert not llm._unbacked(s, []), s


def test_pc_off_offers_pc_power():
    for t in ("Pc off", "turn the pc off in 30 mins", "switch off my computer"):
        assert any("pc_power" in tools for pat, tools in skills.PC_WORDS if pat.search(t)), t


def test_fish_retries_once_on_reset(monkeypatch):
    import requests
    from audio import tts
    calls = []

    def post(text, stream, voice=None):
        calls.append(1)
        if len(calls) == 1:
            raise requests.exceptions.ConnectionError("('Connection aborted.', ConnectionResetError(10054))")
        return "ok"
    monkeypatch.setattr(tts, "_fish_post", post)
    assert tts._fish_request("hi", False) == "ok" and len(calls) == 2
