"""The PC's local model server (Ollama / LM Studio): found when running, a brain in the order, skipped when off."""
from brain import local_llm, providers
import config


def _fake(monkeypatch, servers):
    monkeypatch.setattr(local_llm, "_models", lambda base: servers.get(base))
    local_llm._found.update(at=-1e9, target=None)


def test_pick_prefers_configured_model_then_first():
    assert local_llm.pick(["llama3.2:3b", "qwen3.5:9b"], "qwen3.5:9b") == "qwen3.5:9b"
    assert local_llm.pick(["qwen3.5:9b"], "qwen3.5:9b:latest") == "qwen3.5:9b"
    assert local_llm.pick(["gemma3:4b"], "qwen3.5:9b") == "gemma3:4b"
    assert local_llm.pick([], "x") is None


def test_detect_ollama_then_lm_studio_and_off(monkeypatch):
    monkeypatch.setattr(config, "LOCAL_MODEL", "qwen3.5:9b")
    _fake(monkeypatch, {"http://localhost:1234": ["qwen3.5-9b-instruct"]})
    t = local_llm.detect(force=True)
    assert t["url"] == "http://localhost:1234/v1/chat/completions" and t["model"] == "qwen3.5-9b-instruct"
    _fake(monkeypatch, {})
    assert local_llm.detect(force=True) is None and not local_llm.enabled()
    monkeypatch.setattr(config, "LOCAL_MODEL", "off")
    _fake(monkeypatch, {"http://localhost:11434": ["qwen3.5:9b"]})
    assert local_llm.detect(force=True) is None


def test_local_in_brain_order_only_while_running(monkeypatch):
    monkeypatch.setattr(config, "LOCAL_MODEL", "qwen3.5:9b")
    monkeypatch.setattr(config, "BRAIN_ORDER", ["groq", "local", "claude"])
    monkeypatch.setattr(config, "LOCAL_FIRST", False)
    _fake(monkeypatch, {"http://localhost:11434": ["nomic-embed-text", "qwen3.5:9b"]})
    assert "local" in providers.order()
    [t] = providers.free_targets("local")
    assert t["model"] == "qwen3.5:9b" and t["tools"] and providers.is_free("local")
    monkeypatch.setattr(config, "LOCAL_FIRST", True)
    assert providers.order()[0] == "local"
    _fake(monkeypatch, {})
    assert "local" not in providers.order() and providers.free_targets("local") == []


def test_prefers_the_hikari_copy_and_turns_thinking_off(monkeypatch):
    from brain import local_llm
    assert local_llm.pick(["qwen3.5:9b", "hikari-qwen3.5:latest"], "nothing") == "hikari-qwen3.5:latest"
    assert local_llm.pick(["qwen3.5:9b", "hikari-qwen3.5:latest"], "qwen3.5:9b") == "qwen3.5:9b"
    monkeypatch.setattr(config, "LOCAL_MODEL", "hikari-qwen3.5")
    monkeypatch.setattr(local_llm, "_off_until", 0)
    _fake(monkeypatch, {"http://localhost:11434": ["hikari-qwen3.5:latest"]})
    t = local_llm.brain_target()
    assert t and t["extra"]["reasoning_effort"] == "none"
