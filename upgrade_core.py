"""Self-upgrade pieces shared by PC Hikari (skills/self_upgrade.py) and the room hub (hub/hub_upgrade.py).

- signals(): what went wrong lately, from the request log (stats_log lines) and log text: slow answers,
  the same ask again within 3 minutes, "that's not what I asked", repeated errors, misheard wakes,
  fallbacks to offline. Each is an upgrade candidate {kind, title, evidence, weight 1-2}.
- decide(): the council (council.py, free models) picks up to n candidates.
- TASK: the job text for Claude Code.
- guard(): the gate on Claude Code's diff, outside anything it may edit (Darwin Godel Machine lesson:
  an agent that can edit its own checks games them): protected files, secrets, removed/skipped tests,
  size cap.
Python 3.8, stdlib only (the Nano runs this too). Never raises from signals()/decide().
"""
import os
import re
from collections import Counter

SLOW_MS = 4000      # reply (end of his speech -> first audio) p50 above this = slow
MAX_LINES = 800     # changed lines per upgrade at most

# Claude Code may not touch these (checked on the diff after it ran, not just asked).
PROTECTED = ("config.py", "brain/safety.py", "skills/self_upgrade.py", "hub/hub_upgrade.py", "upgrade_core.py",
             "tests/test_self_upgrade.py", "updater.py", "council.py", "room_hub.py", "hub/install_claude_hub.sh",
             ".github/", ".env", "keys.env", "mcp_servers.json")
SECRET = re.compile(
    r"sk-(?:ant-)?[A-Za-z0-9_-]{20,}|gsk_[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_-]{30,}|gh[pousr]_[A-Za-z0-9]{30,}|"
    r"github_pat_[A-Za-z0-9_]{30,}|xox[abp]-[A-Za-z0-9-]{10,}|-----BEGIN [A-Z ]*PRIVATE KEY|"
    r"(?:API_KEY|TOKEN|SECRET|PASSWORD)\w*\s*[=:]\s*['\"][^'\"\s]{12,}['\"]")

UPGRADE = re.compile(r"\b(?:upgrade|improve) (?:yourself|hikari|nour)\b|\bself[- ]?(?:upgrade|improve)\b", re.I)
UNDO = re.compile(r"\b(?:undo|revert|roll ?back|take back|cancel)\b.{0,20}\bupgrade\b", re.I)
STATUS = re.compile(r"\b(?:how did|how'?s|how is|how are|status of|any news on|what happened (?:to|with))\b"
                    r".{0,15}\bupgrades?\b|\bupgrade status\b", re.I)
CORRECT = re.compile(
    r"\b(?:(?:that'?s |that is )?not what i (?:asked|said|meant|wanted)|i didn'?t (?:ask|say) (?:for )?that|"
    r"no,? i said|you (?:didn'?t|did not) (?:answer|do it|listen|hear me)|you misheard|that'?s wrong|"
    r"wrong answer|you'?re not listening|answer the question|i already (?:asked|told) you)\b", re.I)
ERR = re.compile(r"Traceback|\b\w*(?:Error|Exception)\b|\bfailed\b|couldn'?t|could not", re.I)
MISHEARD = ("[heard sound but couldn't make out words]", "lost my train of thought", "didn't catch that")
OFFLINE = re.compile(r"\[offline\]|free brains (?:all failed|are all busy)", re.I)

TASK = """You are upgrading Hikari, ziad's voice assistant, in this git checkout (a fresh branch from main).

Upgrade: {title}
Evidence: {evidence}

Rules:
- Read `Hikari/AI Start Here.md` first and open only the files its notes point to for this.
- Make the smallest change that does this well. New features are fine when that's what it takes.
- Never touch: {protected}. Never add, change or remove API keys, tokens or passwords anywhere.
- Don't delete, skip or weaken tests. Add or update a test that shows the change works.
- Hub code (hub/, and root files the hub imports) stays Python 3.8 and stdlib-light.
- {test_hint}
- Update the vault as `AI Start Here` says (code note, Known issues, Decisions log, Change history).
- Don't commit, push, switch branches or open a PR: Hikari does that after checking your work.
Reply with one plain sentence for ziad saying what you changed. If no change is needed or it's unsafe,
start your reply with 'NO CHANGE:' and say why."""

COUNCIL_ASK = ("Hikari, ziad's voice assistant, can upgrade himself. Pick the {n} upgrades below that would help "
               "ziad the most right now, judging by the evidence (how often and how bad).\n\n{items}\n\n"
               "Your PICK line is the numbers only, like 'PICK: 1, 3'. The VERDICT names the numbers too.")


def _key(q):
    import stats_log
    return stats_log._key(q)


def norm(line):
    """A log line with numbers, quotes and paths blanked, so repeats group together."""
    line = re.sub(r"(['\"]).*?\1", "'…'", line)
    line = re.sub(r"[A-Za-z]:\\\S+|/\S+/\S+", "<path>", line)
    return re.sub(r"\d+(?:\.\d+)?", "#", line).strip()[:140]


def signals(entries, lines, days=3, summarize=None):
    """entries: request-log dicts (stats_log); lines: log text lines from the same days.
    Returns [{kind, title, evidence, weight}]. Never raises."""
    found = []
    try:
        if entries:
            if summarize is None:
                import stats_log
                summarize = stats_log.summarize
            s = summarize(entries)
            stages = {r[0]: (r[1], r[2], r[3]) for r in s.get("stages") or []}
            reply = stages.get("reply")
            median = s.get("median_ms", 0) or 0
            if (reply and reply[2] >= 5 and reply[0] > SLOW_MS) or median > 2 * SLOW_MS:
                p50 = reply[0] if reply else median
                parts = ["{} p50 {:.1f}s".format(n, v[0] / 1000.0) for n, v in stages.items() if n != "reply"]
                slow = "; ".join("{} ({:.0f}s)".format(q[:60], ms / 1000.0) for q, ms in (s.get("slowest") or [])[:3])
                found.append({"kind": "slow", "title": "Answer faster",
                              "evidence": "reply time p50 {:.1f}s over {} requests".format(p50 / 1000.0, len(entries))
                                          + (" (stages: {})".format(", ".join(parts)) if parts else "")
                                          + ("; slowest: " + slow if slow else ""),
                              "weight": 2 if p50 > 2 * SLOW_MS else 1})
            last, again = None, []
            for e in sorted(entries, key=lambda e: e.get("t", 0)):
                k = _key(e.get("q"))
                if last and k and k == last[0] and e.get("t", 0) - last[1] < 180:
                    again.append(e.get("q", ""))
                last = (k, e.get("t", 0))
            if len(again) >= 2:
                found.append({"kind": "repeat", "title": "Get it right the first time",
                              "evidence": "he asked the same thing again within 3 minutes {} times: ".format(len(again))
                                          + "; ".join(q[:70] for q in again[:4]),
                              "weight": 2 if len(again) >= 4 else 1})
            fixes = [e.get("q", "") for e in entries if CORRECT.search(e.get("q") or "")]
            if fixes:
                found.append({"kind": "correct", "title": "Understand what he asks",
                              "evidence": "he corrected me {} times: ".format(len(fixes))
                                          + "; ".join(q[:70] for q in fixes[:4]),
                              "weight": 2 if len(fixes) >= 2 else 1})
        errs = Counter(norm(x) for x in lines if ERR.search(x) and "upgrade" not in x.lower())
        top = [(k, n) for k, n in errs.most_common(5) if n >= 3]
        if top:
            found.append({"kind": "errors", "title": "Fix repeated errors in the log",
                          "evidence": "; ".join("{}x {}".format(n, k) for k, n in top),
                          "weight": 2 if top[0][1] >= 10 else 1})
        missed = sum(1 for x in lines if any(m in x for m in MISHEARD))
        if missed >= 5:
            found.append({"kind": "wake", "title": "Fewer false wakes and misheard words",
                          "evidence": "{} wakes in {} days where he heard sound but no words, or lost his train "
                                      "of thought".format(missed, days),
                          "weight": 2 if missed >= 15 else 1})
        off = sum(1 for x in lines if OFFLINE.search(x))
        if off >= 3:
            found.append({"kind": "offline", "title": "Fall back to offline less",
                          "evidence": "{} answers in {} days fell back to offline/local or the free brains all "
                                      "failed".format(off, days),
                          "weight": 2 if off >= 10 else 1})
    except Exception as e:  # noqa: BLE001 - a broken signal must not stop the rest
        print("[upgrade] signals failed: {}: {}".format(type(e).__name__, e), flush=True)
    return found


def score(found):
    """How bad things are: the weights of real signals (issues and ideas don't count)."""
    return sum(c.get("weight", 1) for c in found if c.get("kind") not in ("issue", "idea", "asked"))


def details(text):
    """What he asked for after "upgrade yourself", if anything ("... to answer weather faster")."""
    m = UPGRADE.search(text or "")
    rest = (text or "")[m.end():] if m else ""
    rest = re.sub(r"^\W*(?:(?:to|so that|so|and|by|please|you)\W+)*", "", rest, flags=re.I).strip(" .!?")
    return rest if len(rest.split()) >= 3 else ""


def decide(cands, n, members, convene=None, save=None):
    """Pick n candidates: the council when there's a choice and members, else by weight.
    Returns (picks, council result or None). Never raises."""
    ranked = sorted(cands, key=lambda c: -c.get("weight", 1))
    if len(cands) <= n or not members:
        return ranked[:n], None
    import council
    q = COUNCIL_ASK.format(n=n, items="\n".join("{}. {}: {}".format(i, c["title"], c["evidence"])
                                                for i, c in enumerate(cands, 1)))
    try:
        r = (convene or council.convene)(q, members, context="Here you choose upgrades for Hikari himself.")
    except Exception as e:  # noqa: BLE001
        print("[upgrade] council failed: {}".format(e), flush=True)
        return ranked[:n], None
    if save:
        save(r)
    picked = []

    def take(text):
        for x in re.findall(r"\b\d+\b", text or ""):
            i = int(x) - 1
            if 0 <= i < len(cands) and cands[i] not in picked and len(picked) < n:
                picked.append(cands[i])
    take(r.get("verdict"))
    for pick, _ in sorted((r.get("votes") or {}).items(), key=lambda kv: -kv[1]):
        take(pick)
    for c in ranked:
        if len(picked) < n and c not in picked:
            picked.append(c)
    return picked, r


def slug(text):
    return (re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-") or "upgrade")[:32]


def task(c, test_hint):
    return TASK.format(title=c["title"], evidence=c["evidence"], protected=", ".join(PROTECTED), test_hint=test_hint)


def guard(names, patch):
    """Why this diff can't go in, or "" if it may. names: [(status, path)] from `git diff --name-status`."""
    if not names:
        return "nothing changed"
    for status, path in names:
        p = path.replace("\\", "/")
        if any(p == x or (x.endswith("/") and p.startswith(x)) or os.path.basename(p) == x for x in PROTECTED):
            return "it changed {}, which only a person may change".format(p)
        if status.startswith("D") and p.startswith("tests/"):
            return "it deleted the test file {}".format(p)
    added = [x[1:] for x in patch.splitlines() if x.startswith("+") and not x.startswith("+++")]
    removed = [x[1:] for x in patch.splitlines() if x.startswith("-") and not x.startswith("---")]
    if any(SECRET.search(x) for x in added):
        return "it added something that looks like a key or password"
    gone = sum(1 for x in removed if re.match(r"\s*(?:async )?def test_", x)) - \
        sum(1 for x in added if re.match(r"\s*(?:async )?def test_", x))
    if gone > 0:
        return "it removed {} test(s)".format(gone)
    if any(re.search(r"pytest\.mark\.(?:skip|xfail)|@unittest\.skip|pytest\.skip\(", x) for x in added):
        return "it skipped tests"
    if len(added) + len(removed) > MAX_LINES:
        return "the change is too big ({} lines; the cap is {})".format(len(added) + len(removed), MAX_LINES)
    return ""


def spoken(results):
    """One short summary of a run's results, for voice/Telegram/the activity log."""
    parts = []
    for r in results:
        if r.get("status") == "pr":
            parts.append("{}: PR {} is up and {}.".format(r["title"], r["pr"], r.get("merge", "waits for CI")))
        elif r.get("status") == "no change":
            parts.append("{}: Claude Code found nothing to change ({}).".format(r["title"], (r.get("why") or "")[:100]))
        else:
            parts.append("{}: not done, {}.".format(r["title"], (r.get("why") or "")[:140]))
    return "Upgrades finished, sir. " + " ".join(parts)
