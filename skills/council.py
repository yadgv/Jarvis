"""The council of AIs on the PC: "Hikari, ask the council: should I take the bus or bike today?"
Several free models answer alone, rank each other's answers anonymously, and a chairman gives one
verdict with the dissent (see council.py at the repo root, shared with the room hub).
Free models only, unless he says "with Claude": that's his yes for Claude to chair this one
(his Claude plan through Claude Code when it's installed, else the API). The full debate is
saved in memory/council.jsonl; "what did the council say" reads the last one back."""
import os
import shutil
import subprocess
import sys

import config
import skills

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import council  # noqa: E402

LOG = "council.jsonl"


def _keys():
    keys = {k: getattr(config, k, None) for _, k, _, _ in council.TABLE}
    keys["CLOUDFLARE_ACCOUNT_ID"] = getattr(config, "CLOUDFLARE_ACCOUNT_ID", None)
    return keys


def _claude_chair():
    """Claude as chairman: Claude Code on his plan if installed, else the API (paid)."""
    if shutil.which("claude"):
        from skills import claude_code

        def ask(messages):
            prompt = "\n\n".join(m["content"] for m in messages)
            folder = os.path.join(config.MEMORY_DIR, "think")
            os.makedirs(folder, exist_ok=True)
            out = subprocess.run([shutil.which("claude"), "-p", prompt, "--max-turns", "1"], cwd=folder,
                                 capture_output=True, text=True, encoding="utf-8", timeout=90, env=claude_code._env())
            if out.returncode or not out.stdout.strip():
                raise RuntimeError((out.stderr or "no answer")[:200])
            return out.stdout.strip()
        return {"name": "Claude (your plan)", "ask": ask}
    if getattr(config, "ANTHROPIC_API_KEY", None):
        from brain import llm

        def ask(messages):
            msg = llm._client.messages.create(model=getattr(config, "COUNCIL_CLAUDE_MODEL", config.LLM_MODEL),
                                              max_tokens=2000, system=messages[0]["content"],
                                              messages=[{"role": "user", "content": messages[1]["content"]}])
            llm._count_claude(msg)
            return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
        return {"name": "Claude", "ask": ask}
    return None


def ask_council(a):
    question = (a.get("question") or "").strip()
    q = council.question_of(question) or question
    if len(q.split()) < 2:
        return "Ask him what the council should decide."
    members = council.members_from_keys(_keys())
    if not members:
        return "The council can't meet: no free model keys (GROQ_API_KEY etc.) are in .env. Tell him."
    chair = _claude_chair() if (a.get("with_claude") or council.wants_claude(question)) else None
    skills.progress("Calling the council, sir. A few seconds.")
    print(f"[council] {len(members)} members{' + Claude chair' if chair else ''}: {q[:120]}")
    r = council.convene(q, members, chair=chair)
    council.save(os.path.join(config.MEMORY_DIR, LOG), r)
    return council.DONE + " " + r["spoken"]


def last_council(a):
    import json
    try:
        with open(os.path.join(config.MEMORY_DIR, LOG), encoding="utf-8") as f:
            r = json.loads(f.readlines()[-1])
    except (OSError, ValueError, IndexError):
        return "The council hasn't met yet."
    return council.detail(r)


SKILLS = [
    {
        "name": "ask_council",
        "description": ("Convene the council of AIs: several different free models answer on their own, rank each "
                        "other anonymously, and a chairman gives one verdict with the dissent. Use when he asks for "
                        "the council, or asks for several AI opinions on a decision. Takes 10-30 seconds."),
        "parameters": {"type": "object", "properties": {
            "question": {"type": "string", "description": "The decision or question, in his words"},
            "with_claude": {"type": "boolean", "description": "Only if he said to use Claude (it chairs)"}},
            "required": ["question"]},
        "run": ask_council,
    },
    {
        "name": "last_council",
        "description": "What the council said last time: each adviser's answer, score and pick.",
        "parameters": {"type": "object", "properties": {}},
        "run": last_council,
    },
]
