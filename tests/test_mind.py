"""Hikari's mind (mind.py): linked markdown notes, recall, background tasks, the idle thinker, sync."""
import ast
import os
import sys
import time
from datetime import datetime

import mind

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Clock:
    def __init__(self, t=None):
        self.t = t or datetime(2026, 12, 9, 12, 0).timestamp()

    def __call__(self):
        return self.t


def make(tmp_path, name="m", **kw):
    clock = kw.pop("clock", None) or Clock()
    told = []
    m = mind.Mind(str(tmp_path / name), clock=clock, log=lambda *a: None,
                  notify=lambda key, text: told.append((key, text)), **kw)
    return m, clock, told


def test_mind_is_python_38():
    with open(os.path.join(ROOT, "mind.py")) as f:
        ast.parse(f.read(), feature_version=(3, 8))


def test_notes_are_obsidian_markdown_and_survive_reload(tmp_path):
    m, clock, _ = make(tmp_path)
    a = m.add("idea", "Build a solar charger for the hub", "Use a 20 W panel")
    b = m.add("idea", "Make the hub run on a solar battery")
    m.update(a["id"], links=[b["id"]])
    path = m.paths[a["id"]]
    assert path.endswith(".md") and os.sep + "Ideas" + os.sep in path
    text = open(path, encoding="utf-8").read()
    assert text.startswith("---\n") and "# Build a solar charger" in text and "[[{}]]".format(b["id"]) in text
    again = mind.Mind(m.root, clock=clock, log=lambda *a: None)
    got = again.notes[a["id"]]
    assert got["title"] == a["title"] and got["body"] == "Use a 20 W panel" and got["links"] == [b["id"]]


def test_same_note_is_folded_not_duplicated(tmp_path):
    m, _, _ = make(tmp_path)
    a = m.add("fact", "His sister is called Mona")
    b = m.add("fact", "his sister is called Mona", "She lives in Cairo")
    assert a["id"] == b["id"] and len(m.live("fact")) == 1 and "Cairo" in b["body"]


def test_search_and_recall_find_the_relevant_note_and_its_links(tmp_path):
    m, _, _ = make(tmp_path)
    solar = m.add("idea", "Solar panel on the balcony for the hub")
    m.add("fact", "His exam in thermodynamics is on Friday")
    batt = m.add("idea", "Ziad buys lithium cells cheaply", "LiFePO4 pack")
    m.update(solar["id"], links=[batt["id"]])
    hits = m.search("what about the solar panel?")
    assert hits[0]["id"] == solar["id"] and batt["id"] in [h["id"] for h in hits]
    lines = m.recall("when is my thermodynamics exam")
    assert lines and "thermodynamics" in lines[0]


def test_hard_limit_tasks_are_saved_but_never_run(tmp_path):
    m, clock, _ = make(tmp_path, think=lambda s, u: "x")
    t = m.add_task("buy the cheapest GPU and pay with my credit card", job="think")
    assert t["status"] == "waiting" and not t.get("job")
    clock.t += 3600
    assert m.tick() == 0


def test_think_task_runs_passes_then_sums_up(tmp_path):
    calls = []

    def think(system, user):
        calls.append(system)
        return "point {}".format(len(calls))
    m, clock, told = make(tmp_path, think=think)
    t = m.add_task("how to cool the Nano better", job="think", passes=2, every_hours=1)
    clock.t += 120
    assert m.tick() == 1 and m.notes[t["id"]]["status"] == "running"
    assert m.tick() == 0  # not due again for an hour
    clock.t += 3700
    m.tick()
    note = m.notes[t["id"]]
    assert note["status"] == "done" and "Summary: point 2" in note["body"] and "last pass" in calls[-1]
    assert any(n["title"].startswith("Thought through") for n in m.live("insight"))
    assert told and "finished thinking" in told[-1][1]


def test_failing_task_gives_up_and_is_flagged(tmp_path):
    m, clock, told = make(tmp_path, think=lambda s, u: "")
    t = m.add_task("plan the garden", job="think")
    for _ in range(mind.MAX_FAILS):
        clock.t += 4000
        m.tick()
    assert m.notes[t["id"]]["status"] == "failed"
    did = m.sleep_pass()
    assert any("failed" in p for p in did["problems"]) and any("plan the garden" in x[1] for x in told)


def test_watch_tells_him_when_the_page_changes(tmp_path):
    pages = ["price 10", "price 10", "price 8"]
    m, clock, told = make(tmp_path, fetch=lambda url: pages.pop(0))
    t = m.add_task("watch https://example.com/gpu", job="watch", url="https://example.com/gpu", every_hours=1)
    for _ in range(3):
        clock.t += 3700
        m.tick()
    assert len(told) == 1 and "changed" in told[0][1] and m.notes[t["id"]]["runs"] == 3


def test_tasks_run_only_on_the_primary_device(tmp_path):
    pc, clock, _ = make(tmp_path, "pc", host="pc", think=lambda s, u: "ok", primary=False)
    t = pc.add_task("ideas for the robot arm", job="think")
    assert t["runner"] == "hub"
    clock.t += 3600
    assert pc.tick() == 0


def test_sleep_pass_consolidates_journal_links_and_resurfaces(tmp_path):
    answers = {"read one day": '{"facts": ["He works at the bike shop on Saturdays"], "ideas": '
                               '["A bike shop inventory app"], "todos": []}'}

    def think(system, user):
        return next((v for k, v in answers.items() if k in system), "")
    m, clock, told = make(tmp_path, think=think)
    old = m.add("idea", "An inventory app for small shops")
    m.episode("I work at the bike shop on Saturdays, maybe I should build them an app", "Good idea, sir.")
    clock.t += 86400  # next day: yesterday's journal gets consolidated
    did = m.sleep_pass()
    assert did["consolidated"] == 1
    assert any("bike shop" in n["title"] for n in m.live("fact"))
    app = next(n for n in m.live("idea") if "bike shop inventory" in n["title"])
    assert old["id"] in app["links"] or app["id"] in m.notes[old["id"]]["links"]
    assert os.path.exists(os.path.join(m.root, "Today.md"))
    clock.t += 20 * 86400
    did = m.sleep_pass()
    assert did["stale"] and any("old idea" in x[1] for x in told)


def test_duplicates_merge_into_one(tmp_path):
    m, clock, _ = make(tmp_path)
    a = m.add("idea", "LED strip that follows the music in my room", "")
    mind.DUP, keep = 0.99, mind.DUP
    try:
        b = m.add("idea", "LED strip that follows music around the room")
    finally:
        mind.DUP = keep
    assert a["id"] != b["id"]
    did = m.sleep_pass()
    assert did["merged"] == 1 and len(m.live("idea")) == 1


def test_host_checks_become_problems_once_and_clear(tmp_path):
    issues = ["the helper Nano has been down for over an hour"]
    m, clock, told = make(tmp_path, checks=[lambda: list(issues)])
    m.sleep_pass()
    m.sleep_pass()
    assert len(told) == 1 and "helper Nano" in told[0][1]
    issues.clear()
    m.sleep_pass()
    assert not [p for p in m.live("problem") if p["status"] == "todo"]


def test_sync_newer_wins_both_ways(tmp_path):
    hub, hclock, _ = make(tmp_path, "hub", host="hub")
    pc, pclock, _ = make(tmp_path, "pc", host="pc")
    idea = pc.add("idea", "A night mode for the orb")
    hub.add("fact", "He prefers tea over coffee")
    assert hub.sync(pc.serve_sync) == 1
    assert idea["id"] in hub.notes and any("tea" in n["title"] for n in pc.live("fact"))
    hclock.t += 60
    hub.update(idea["id"], body="Dim the orb after 11 PM")
    pclock.t += 120
    hub.sync(pc.serve_sync)
    assert pc.notes[idea["id"]]["body"] == "Dim the orb after 11 PM"
    hub.forget(idea["id"])
    hub.sync(pc.serve_sync)
    assert pc.notes[idea["id"]]["status"] == "deleted" and idea["id"] not in [n["id"] for n in pc.live()]
    assert pc.merge([{"id": "../../evil", "kind": "idea", "title": "x", "stamp": 9e12}]) == 0


def test_voice_commands(tmp_path):
    m, clock, _ = make(tmp_path, think=lambda s, u: "ok")
    assert "Saved that idea" in m.answer("I have an idea: a plant watering robot for my desk")
    assert "plant watering" in m.answer("what ideas do I have about plants")
    assert "On it" in m.answer("think about a better wake word in the background")
    assert "better wake word" in m.answer("what are you thinking about?")
    assert "Added" in m.answer("add a task: email professor about the lab tomorrow")
    task = next(n for n in m.live("task") if "professor" in n["title"])
    assert task.get("due") and not task.get("job")
    assert "professor" in m.answer("what are my tasks")
    assert "Marked done" in m.answer("I'm done with emailing the professor")
    assert "won't work on it" in m.answer("think about how to pay my credit card in the background")
    assert "Nothing's wrong" in m.answer("is everything okay?")
    assert m.answer("what's the weather") is None


def test_pc_mind_tools(monkeypatch):
    from brain import memory
    from skills import mind_tools
    monkeypatch.setattr(mind_tools, "_hub_paired", lambda: True)
    memory.add_fact("His favourite food is koshari")
    assert any("koshari" in n["title"] for n in mind_tools.get().live("fact"))
    import skills
    out = skills.run("mind_task", {"title": "best way to learn Arabic calligraphy", "background": "think"}) \
        if hasattr(skills, "run") else mind_tools.SKILLS[1]["run"]({"title": "best way to learn Arabic calligraphy",
                                                                     "background": "think"})
    assert "background" in str(out)
    assert any("calligraphy" in line for line in mind_tools.recall_lines("Arabic calligraphy"))
    reply = mind_tools.get().serve_sync({"since": 0, "notes": []})
    assert reply["notes"] and reply["now"]


def test_helper_mind_endpoint_exists():
    with open(os.path.join(ROOT, "hub", "helper_node.py")) as f:
        src = f.read()
    assert '"/mind"' in src and "def complete" in src
    sys.path[:0] = [os.path.join(ROOT, "hub")]
    import helper_link
    h = helper_link.Helper(os.devnull, log=lambda *a: None)
    assert h.complete("s", "u") is None  # no helper: nothing, no crash
    assert time.time()


def test_hard_limits_match_agency():
    sys.path[:0] = [os.path.join(ROOT, "hub")]
    import agency
    assert mind.HARD_NO.pattern == agency.HARD_NO.pattern


def test_journal_is_kept_until_the_model_answers(tmp_path):
    answer = [""]
    m, clock, _ = make(tmp_path, think=lambda s, u: answer[0])
    m.episode("I want to start running every morning before class", "Good plan, sir.")
    clock.t += 86400
    assert m.sleep_pass()["consolidated"] == 0
    answer[0] = '{"facts": [], "ideas": [], "todos": ["Start running every morning before class"]}'
    clock.t += 3600
    assert m.sleep_pass()["consolidated"] == 1 and any("running" in n["title"] for n in m.live("task"))


def test_message_refused_in_quiet_hours_comes_later(tmp_path):
    ok = [False]
    told = []
    clock = Clock()
    m = mind.Mind(str(tmp_path / "q"), clock=clock, log=lambda *a: None, checks=[lambda: ["mic is off"]],
                  notify=lambda key, text: (told.append(text), ok[0])[1])
    m.sleep_pass()
    assert m.state["pending"]
    ok[0] = True
    clock.t += 1800
    m.sleep_pass()
    assert not m.state["pending"] and len(told) == 2


def test_his_obsidian_edits_are_picked_up(tmp_path):
    m, clock, _ = make(tmp_path)
    a = m.add("idea", "Desk lamp that dims at night")
    old = a["stamp"]
    path = m.paths[a["id"]]
    text = open(path, encoding="utf-8").read().replace("Desk lamp that dims at night\n", "Desk lamp that dims at night\n\nUse a Govee bulb\n")
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    os.utime(path, (time.time() + 5, time.time() + 5))
    with open(os.path.join(m.root, "Ideas", "Robot cat feeder.md"), "w", encoding="utf-8") as f:
        f.write("# Robot cat feeder\nServo + 3D printed hopper\n")
    clock.t += 60
    assert m.rescan() == 2
    assert "Govee" in m.notes[a["id"]]["body"] and m.notes[a["id"]]["stamp"] > old
    cat = next(n for n in m.live("idea") if n["title"] == "Robot cat feeder")
    assert "hopper" in cat["body"] and cat["source"] == "obsidian"
    assert m.rescan() == 0


def test_numeric_title_stays_text(tmp_path):
    m, clock, _ = make(tmp_path, think=lambda s, u: "ok")
    t = m.add_task("2027", job="think")
    again = mind.Mind(m.root, clock=clock, log=lambda *a: None, think=lambda s, u: "ok")
    assert again.notes[t["id"]]["title"] == "2027"
    clock.t += 3600
    assert again.tick() == 1
