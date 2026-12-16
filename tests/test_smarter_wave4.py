"""Wave four (brain): fewer fresh/planner misfires, better fact recall, multi-step quick commands with no model."""
from brain import fresh, memory, planner
from test_cheapest_brain import brain  # noqa: F401 (fixture)


def test_fresh_catches_more_live_questions():
    for t in ("did the leafs win last night?", "is the raptors game on tonight?", "who is winning the jays game",
              "who is the president of the us", "when does gta 6 come out"):
        assert fresh.needs_search(t), t


def test_fresh_skips_lookalikes():
    for t in ("what is the current through a 10 ohm resistor", "what is 20% of 2026", "who won world war 2",
              "what happened in 1066", "what does latest mean", "how many days are in 2028"):
        assert not fresh.needs_search(t), t


def test_planner_keeps_message_and_reminder_text_together():
    for t in ("remind me to call mom and tell her I am late", "text sam and ask if he is coming",
              "play stop and stare", "copy and paste this"):
        assert planner.steps(t) == [], t
    assert planner.steps("email my teacher and ask for an extension, then set a timer for 5 minutes") == [
        "email my teacher and ask for an extension", "set a timer for 5 minutes"]
    assert planner.steps("tell sam I am late and then play lofi") == ["tell sam I am late", "play lofi"]
    assert planner.steps("open chrome and search for cats") == ["open chrome", "search for cats"]


def test_recall_matches_other_words_for_the_same_thing():
    facts = ["My mother was born on March 3", "Ziad is allergic to peanuts", "His favourite game is Minecraft"]
    facts += [f"filler fact number {i} here" for i in range(30)]
    assert "My mother was born on March 3" in memory.relevant_facts(facts, "when is my mum's birthday", 7, newest=2)
    assert "Ziad is allergic to peanuts" in memory.relevant_facts(facts, "do I have any allergies", 7, newest=2)
    assert "His favourite game is Minecraft" in memory.relevant_facts(facts, "what games do I like", 7, newest=2)


def test_fuller_fact_replaces_the_one_it_covers(monkeypatch, tmp_path):
    import config
    monkeypatch.setattr(config, "MEMORY_DIR", str(tmp_path))
    memory.add_fact("I like pizza a lot")
    memory.add_fact("my sister is called Mona")
    memory.add_fact("I like pizza a lot, especially pepperoni")
    assert memory.load_facts() == ["my sister is called Mona", "I like pizza a lot, especially pepperoni"]


def test_several_quick_commands_need_no_model(brain, monkeypatch):
    import config
    monkeypatch.setattr(config, "QUICK_COMMANDS", True)
    ran = []
    monkeypatch.setattr(brain.llm.skills, "run", lambda n, a: ran.append(n) or "Done.")
    out = list(brain.llm.think_stream("turn off the lights and set a 10 minute timer"))
    assert ran == ["light", "set_timer"] and out == ["Done. Done."]
    assert brain.sent == []


def test_quick_steps_hand_the_rest_to_the_model(brain, monkeypatch):
    import config
    from test_cheapest_brain import calls_tool, says
    monkeypatch.setattr(config, "QUICK_COMMANDS", True)
    ran = []
    monkeypatch.setattr(brain.llm.skills, "run", lambda n, a: ran.append(n) or "Done.")
    brain.replies += [calls_tool("play_music", {"query": "lofi"}), says("Lights off and lofi is on.")]
    out = list(brain.llm.think_stream("turn off the lights and play lofi"))
    assert out == ["Lights off and lofi is on."] and ran == ["play_music"]   # one wasn't quick: model does both
