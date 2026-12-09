"""Hikari's mind on the PC (mind.py at the repo root does the work): notes he keeps himself (ideas, tasks,
facts, people), background thinking / watching, and the idle thinker that tends it.

Store: memory/mind/ (open it in Obsidian as a vault). Local model: Ollama (LOCAL_MODEL) first, then the
free cloud brains (never Claude). Background jobs run on the room hub when one is paired (it's always on);
the PC runs them only without a hub. Sync with the hub over room_hub.py's /mind/sync. Off with MIND = False."""
import os
import threading

import config
import mind

_mind = None
_lock = threading.Lock()


def _hub_paired():
    try:
        import room_hub
        return bool(room_hub.hub_address())
    except Exception:  # noqa: BLE001
        return False


def think(system, user):
    """Ollama on this PC, then the free cloud brains. Never Claude (background work)."""
    model = getattr(config, "LOCAL_MODEL", "")
    if model:
        try:
            import requests
            from brain import local_llm
            r = requests.post(local_llm.URL, timeout=(4, 120), json={
                "model": model, "stream": False, "max_tokens": 500,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]})
            r.raise_for_status()
            text = r.json()["choices"][0]["message"]["content"].strip()
            if text:
                return text
        except Exception as e:  # noqa: BLE001
            print(f"[mind] local model skipped ({type(e).__name__})")
    try:
        from brain import llm
        return llm.complete(system, user, max_tokens=500, small=True, free_only=True)
    except Exception as e:  # noqa: BLE001
        print(f"[mind] no free model for the thinker ({type(e).__name__})")
        return None


def embed(text):
    """Optional: MIND_EMBED_MODEL = "nomic-embed-text" in config.py (ollama pull nomic-embed-text)."""
    model = getattr(config, "MIND_EMBED_MODEL", "")
    if not model:
        return None
    import requests
    base = getattr(config, "LOCAL_MODEL_URL", "http://localhost:11434/v1/chat/completions").split("/v1/")[0]
    r = requests.post(base + "/api/embed", json={"model": model, "input": text[:2000]}, timeout=(3, 30))
    r.raise_for_status()
    return (r.json().get("embeddings") or [None])[0]


def _notify(key, text):
    """Spoken on the PC, never at night (23:00-8:00): False = the mind tries again on a later pass."""
    import time as _t
    hour = _t.localtime().tm_hour
    if hour >= 23 or hour < 8:
        return False
    from skills import timers
    print(f"[mind] {text}")
    if timers.announce:
        timers.announce(text)
    return True


def get():
    """The PC's mind (made on first use; old facts.json facts become fact notes once)."""
    global _mind
    with _lock:
        if _mind is None:
            _mind = mind.Mind(os.path.join(config.MEMORY_DIR, "mind"), host="pc", think=think, embed=embed,
                              notify=_notify, primary=lambda: not _hub_paired())
            if not _mind.state.get("facts_imported"):
                from brain import memory
                for fact in memory.load_facts():
                    _mind.add("fact", fact, source="facts.json")
                _mind.state["facts_imported"] = True
                _mind.save_state()
        return _mind


def enabled():
    return getattr(config, "MIND", True)


def recall_lines(about, k=None):
    """For the prompt. [] if off or anything goes wrong."""
    if not enabled():
        return []
    try:
        return get().recall(about, k=k or getattr(config, "MIND_IN_PROMPT", 5))
    except Exception as e:  # noqa: BLE001
        print(f"[mind] recall skipped ({type(e).__name__})")
        return []


def episode(said, reply, src="voice"):
    if enabled():
        try:
            get().episode(said, reply, src)
        except Exception as e:  # noqa: BLE001
            print(f"[mind] journal skipped ({type(e).__name__})")


def fact_saved(fact):
    if enabled():
        try:
            get().add("fact", fact, source="said")
        except Exception as e:  # noqa: BLE001
            print(f"[mind] fact note skipped ({type(e).__name__})")


def start():
    if enabled():
        threading.Thread(target=get().loop, daemon=True, name="mind").start()


def _run(fn):
    def run(a):
        try:
            return fn(get(), a)
        except Exception as e:  # noqa: BLE001
            return f"Mind error: {type(e).__name__}: {e}"
    return run


def _note(m, a):
    kind = a.get("kind", "idea")
    note = m.add(kind if kind in ("idea", "fact", "person") else "idea", a.get("title", ""), a.get("details", ""),
                 source="said")
    return f"Saved as a {note['kind']} note." if note else "Nothing to save."


def _task(m, a):
    job = {"nudge": "remind"}.get(a.get("background"), a.get("background"))
    job = job if job in ("think", "watch", "remind") else None
    if job == "remind" and not mind.due_in(a.get("due", "")):
        return "A background reminder needs a due like 'in 3 hours' or 'tomorrow'."
    if job == "watch" and not str(a.get("url", "")).startswith(("http://", "https://")):
        return "A watch needs a web address (http or https)."
    note = m.add_task(a.get("title", ""), job=job, url=a.get("url"), every_hours=a.get("every_hours"),
                      due=mind.due_in(a.get("due", ""), m.clock()) if a.get("due") else None, body=a.get("details", ""))
    if not note:
        return "Nothing to add."
    if note.get("status") == "waiting":
        return "Saved, but I won't run it on my own: it touches money, deleting or passwords."
    return {"think": "I'll think about it in the background and tell him when I'm done.",
            "watch": "Watching that page; I'll tell him when it changes.",
            "remind": "I'll remind him then."}.get(job, "Added to his tasks.")


def _search(m, a):
    hits = m.search(a.get("query", ""), k=8, kinds=tuple(a["kinds"]) if a.get("kinds") else None)
    if not hits:
        return "Nothing in memory about that."
    return "\n".join(f"[{n['kind']}{'/' + n['status'] if n.get('status') else ''}] {n['title']}: "
                     f"{(n.get('body') or '')[:300]}" for n in hits)


def _done(m, a):
    hits = m.search(a.get("title", ""), k=1, kinds=("task",))
    if not hits:
        return "No task like that."
    m.update(hits[0]["id"], status="done")
    return f"Marked done: {hits[0]['title']}"


def _status(m, a):
    return m.status_text()


SKILLS = [
    {"name": "mind_note", "description": (
        "Save an idea, fact or person to Hikari's long-term mind (linked notes he tends in the background). "
        "Use for ideas, plans, people in his life and things to keep; a short title plus optional details."),
     "parameters": {"type": "object", "properties": {
         "kind": {"type": "string", "enum": ["idea", "fact", "person"]}, "title": {"type": "string"},
         "details": {"type": "string"}}, "required": ["title"]},
     "run": _run(_note)},
    {"name": "mind_task", "description": (
        "Add a task. background='think' = Hikari thinks about it on his own every few hours for a day or two "
        "with the free local model and reports back (an idea or question to mull over); background='watch' = "
        "check a web page (url) every few hours and say when it changes; no background = a todo for him "
        "(due like 'tomorrow' or 'in 3 days'); background='nudge' = a nudge at the due time."),
     "parameters": {"type": "object", "properties": {
         "title": {"type": "string"}, "details": {"type": "string"},
         "background": {"type": "string", "enum": ["think", "watch", "nudge", "none"]}, "url": {"type": "string"},
         "every_hours": {"type": "number"}, "due": {"type": "string"}}, "required": ["title"]},
     "run": _run(_task)},
    {"name": "mind_search", "description": (
        "Search Hikari's long-term mind (ideas, tasks, facts, people, insights, problems) for anything about a topic."),
     "parameters": {"type": "object", "properties": {
         "query": {"type": "string"}, "kinds": {"type": "array", "items": {"type": "string"}}},
         "required": ["query"]},
     "run": _run(_search)},
    {"name": "mind_task_done", "description": "Mark one of his tasks done (by its words).",
     "parameters": {"type": "object", "properties": {"title": {"type": "string"}}, "required": ["title"]},
     "run": _run(_done)},
    {"name": "mind_status", "description": (
        "What Hikari's mind holds and is doing: note counts, open and background tasks, problems spotted, "
        "latest insights. Use for 'what are you working on', 'is everything okay', 'what's on your mind'."),
     "parameters": {"type": "object", "properties": {}},
     "run": _run(_status)},
]
