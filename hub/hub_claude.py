"""Claude for the hub while the PC is off ("think hard", "ask Claude").

Two ways in, tried in order:
  1. Claude Code on the hub (subscription, no extra cost). JetPack 4 is too old for it
     (Ubuntu 18.04, glibc 2.27), so hub/install_claude_hub.sh puts it in a small Docker
     container and writes ~/.jarvis-hub/claude, a wrapper that runs `claude -p` there
     with the long-lived token from `claude setup-token` on the PC.
  2. The Anthropic API with ANTHROPIC_API_KEY in ~/.jarvis-hub/keys.env (paid).

Only used when he asks for Claude by name (that is his yes for that one question).
A monthly cap (HUB_CLAUDE_MONTHLY_CALLS, default 60) keeps it from eating his limit;
API calls also stop at HUB_CLAUDE_MONTHLY_USD (default 5). Python 3.8, stdlib only.
"""
import json
import os
import subprocess
import time
import urllib.request

HUB_DIR = os.path.expanduser("~/.jarvis-hub")
RUNNER = os.path.join(HUB_DIR, "claude")
USAGE_FILE = os.path.join(HUB_DIR, "claude_usage.json")
API_URL = "https://api.anthropic.com/v1/messages"
API_MODEL = "claude-sonnet-5-6"
# Rough $ per million tokens (in, out) for the budget guard; override with HUB_CLAUDE_PRICE="2,10".
API_PRICE = (2.0, 10.0)
SYSTEM = ("You are Hikari, Ziad's home assistant, answering out loud through his room speaker. "
          "He reached you by saying 'think hard' or 'ask Claude': just answer the question. Call him sir. Reply in at most four short spoken sentences: no markdown, lists or code.")


def _month():
    return time.strftime("%Y-%m")


def usage(path=None):
    """This month's {"month", "calls", "usd"}; a new month starts at zero."""
    try:
        with open(path or USAGE_FILE, encoding="utf-8") as f:
            u = json.load(f)
        if u.get("month") == _month():
            return u
    except (OSError, ValueError):
        pass
    return {"month": _month(), "calls": 0, "usd": 0.0}


def _save(u, path=None):
    try:
        os.makedirs(os.path.dirname(path or USAGE_FILE), exist_ok=True)
        with open(path or USAGE_FILE, "w", encoding="utf-8") as f:
            json.dump(u, f)
    except OSError:
        pass


def _num(keys, name, default):
    try:
        return float(keys.get(name) or default)
    except (TypeError, ValueError):
        return float(default)


def way(keys, runner=None):
    """"cli", "api" or None: how the hub can reach Claude right now."""
    r = runner or RUNNER
    if os.path.isfile(r) and os.access(r, os.X_OK):
        return "cli"
    if keys.get("ANTHROPIC_API_KEY"):
        return "api"
    return None


def over_cap(keys, u=None, kind=None):
    """Why not (a sentence for him), or "" when there's room this month."""
    u = u or usage()
    if u["calls"] >= _num(keys, "HUB_CLAUDE_MONTHLY_CALLS", 60):
        return "I've used Claude {} times this month from the hub, which is the cap.".format(int(u["calls"]))
    if kind == "api" and u["usd"] >= _num(keys, "HUB_CLAUDE_MONTHLY_USD", 5):
        return "The hub's Claude budget for this month is used up."
    return ""


def _cli(prompt, runner, timeout):
    p = subprocess.run([runner, "-p", prompt, "--append-system-prompt", SYSTEM, "--output-format", "text",
                        "--disallowedTools", "Bash,Edit,Write,NotebookEdit,WebFetch"],
                       stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
    out = p.stdout.decode("utf-8", "replace").strip()
    if p.returncode != 0 or not out:
        raise RuntimeError("claude exited {}: {}".format(p.returncode, p.stderr.decode("utf-8", "replace")[-300:]))
    return out, 0.0


def _api(prompt, keys, timeout):
    body = json.dumps({"model": keys.get("HUB_CLAUDE_MODEL") or API_MODEL, "max_tokens": 4000, "system": SYSTEM,
                       "output_config": {"effort": "low"},   # it always thinks first, and that counts as output
                       "messages": [{"role": "user", "content": prompt}]}).encode("utf-8")
    req = urllib.request.Request(API_URL, data=body, headers={
        "x-api-key": keys["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01", "content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read().decode("utf-8"))
    text = " ".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text").strip()
    if not text:
        raise RuntimeError("empty reply")
    try:
        p_in, p_out = [float(x) for x in (keys.get("HUB_CLAUDE_PRICE") or "").split(",")]
    except ValueError:
        p_in, p_out = API_PRICE
    u = data.get("usage") or {}
    return text, (u.get("input_tokens", 0) * p_in + u.get("output_tokens", 0) * p_out) / 1e6


def ask(text, keys, context="", runner=None, usage_path=None, timeout=120, log=print):
    """(reply, None) from Claude, or (None, a sentence saying why not)."""
    kind = way(keys, runner)
    if not kind:
        return None, "Claude isn't set up on the hub yet."
    u = usage(usage_path)
    why = over_cap(keys, u, kind)
    if why:
        return None, why
    prompt = (context.strip() + "\n\n" if context.strip() else "") + text
    try:
        reply, usd = _cli(prompt, runner or RUNNER, timeout) if kind == "cli" else _api(prompt, keys, timeout)
    except Exception as e:  # noqa: BLE001 - any failure falls back to the free brain
        log("Claude ({}) failed: {}: {}".format(kind, type(e).__name__, e))
        return None, "Claude didn't answer from the hub."
    u["calls"] += 1
    u["usd"] = round(u["usd"] + usd, 4)
    _save(u, usage_path)
    return reply, None
