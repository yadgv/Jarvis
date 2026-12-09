"""The council of AIs (Dec 8, ziad): several different models answer a question on their own,
review each other's answers without knowing whose is whose, then a chairman gives one verdict
with the dissent noted. Shared by PC Hikari (skills/council.py) and the room hub (hub/nano_hub.py).

How it works (research, Dec 2026):
  1. Opinions: each member answers alone, in parallel (no debate rounds: studies found most of
     the gain of multi-agent debate comes from independent answers plus voting, and debate can
     talk models out of right answers; "Debate or Vote", NeurIPS 2025; "Talk isn't always cheap").
  2. Review: each member ranks the *other* answers, shown shuffled as "Adviser A/B/C" with no
     model names (Karpathy's llm-council; leaving out its own answer and shuffling cut the
     self-preference and position biases of LLM judges). Ranks are summed (Borda count).
     Skipped with fewer than 3 answers.
  3. Chairman: one model reads everything (with scores and picks) and writes the verdict, the
     reason and the strongest disagreement. Claude chairs only when he asks for Claude by name;
     otherwise the best free member does.
Members are the strong free models whose keys exist, one per provider (quality beats variety,
"Rethinking Mixture-of-Agents" 2025, so small/lite models stay out). With fewer than 3 providers,
the best model is asked again at a higher temperature (Self-MoA) to fill the seats.

Python 3.8, needs only requests. Never raises from convene(); a failed member is left out."""
import difflib
import json
import os
import random
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor, wait as _wait

try:
    import requests
except ImportError:  # pragma: no cover
    requests = None

# (name, key in .env / keys.env, OpenAI-style URL, models: best first). A different model
# family per provider where possible, so the council isn't three copies of one model.
TABLE = [
    ("Groq", "GROQ_API_KEY", "https://api.groq.com/openai/v1/chat/completions",
     ["openai/gpt-oss-120b", "qwen/qwen3.8-27b"]),
    ("Cerebras", "CEREBRAS_API_KEY", "https://api.cerebras.ai/v1/chat/completions",
     ["qwen-3-235b-a22b-instruct-2507", "gpt-oss-120b"]),
    ("SambaNova", "SAMBANOVA_API_KEY", "https://api.sambanova.ai/v1/chat/completions", ["gpt-oss-120b"]),
    ("Gemini", "GEMINI_API_KEY", "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
     ["gemini-flash-latest"]),
    ("Mistral", "MISTRAL_API_KEY", "https://api.mistral.ai/v1/chat/completions", ["mistral-medium-latest"]),
    ("GitHub", "GITHUB_MODELS_TOKEN", "https://models.github.ai/inference/chat/completions", ["openai/gpt-4.1-mini"]),
    ("NVIDIA", "NVIDIA_API_KEY", "https://integrate.api.nvidia.com/v1/chat/completions",
     ["nvidia/nemotron-3-ultra-550b-a55b", "meta/llama-3.3-70b-instruct"]),
    ("Z.ai", "ZAI_API_KEY", "https://api.z.ai/api/paas/v4/chat/completions", ["glm-4.7-flash", "glm-4.5-flash"]),
    ("Cloudflare", "CLOUDFLARE_API_TOKEN",
     "https://api.cloudflare.com/client/v4/accounts/{CLOUDFLARE_ACCOUNT_ID}/ai/v1/chat/completions",
     ["@cf/openai/gpt-oss-120b"]),
    ("Cohere", "COHERE_API_KEY", "https://api.cohere.ai/compatibility/v1/chat/completions", ["command-a-03-2025"]),
    ("OpenRouter", "OPENROUTER_API_KEY", "https://openrouter.ai/api/v1/chat/completions",
     ["meta-llama/llama-3.3-70b-instruct:free", "nvidia/nemotron-3.5-super-vl:free"]),
]
MAX_MEMBERS = int(os.getenv("COUNCIL_MEMBERS", "5"))
MIN_SEATS = 3          # filled with extra samples of the best model when fewer providers have keys
STAGE_TIMEOUT = 30     # seconds for each of opinions and review
CHAIR_TIMEOUT = 40
DONE = "The council's verdict:"   # PC: a result starting with this is spoken as is

TRIGGER = re.compile(
    r"\b(?:ask|convene|call|get|consult|summon|gather|use|run it by|check with)\s+(?:the |a |my |your )?"
    r"(?:ai |ais )?council\b|^\W*(?:(?:hey |ok |okay )?(?:hikari|nour)\W+)?council\b|"
    r"\blet (?:the |a )?council (?:decide|vote|weigh in|choose|pick)\b|\bcouncil of (?:the )?(?:ais?|models|advisers?)\b|"
    r"\b(?:put|take) (?:it|this|that) to (?:a |the )?(?:council|vote)\b|\bwhat (?:does|would) the council (?:say|think)\b",
    re.I)
WITH_CLAUDE = re.compile(r"\b(?:with|and|plus|including|use|ask|let) claude\b|\bclaude (?:as|to) (?:chair|judge|decide)",
                         re.I)
_STRIP = re.compile(
    r"^\W*(?:(?:hey |ok |okay )?(?:hikari|nour)\W+)?(?:(?:please |can you |could you |go )*"
    r"(?:ask|convene|call|get|consult|summon|gather|use|run it by|check with)\s+(?:the |a |my |your )?(?:ai |ais )?"
    r"council(?: of (?:the )?(?:ais?|models|advisers?))?|council|let (?:the |a )?council (?:decide|vote|weigh in|choose|pick)"
    r"|(?:put|take) (?:it|this|that) to (?:a |the )?(?:council|vote))\W*(?:(?:about|on|whether|if|to decide|to pick)\W+)?",
    re.I)

OPINION = ("You are one member of a council of independent AI advisers helping Ziad (a student in Courtice, "
           "Ontario) decide something. Think it through on your own; don't hedge. Today is {now}.{context}\n"
           "Reply in under 130 words, plain text: your recommendation first, then the two or three strongest "
           "reasons, then the main risk. If there are clear options, add a last-but-one line 'PICK: <the option, "
           "a few words>'. Last line: 'CONFIDENCE: <0-100>'.")
REVIEW = ("You are reviewing other advisers' answers to Ziad's question. You don't know who wrote them. "
          "Judge which is most correct, useful and honest for him, and name any factual mistake in one line. "
          "Ignore length and style. End with exactly one line: 'RANKING: <letters, best first, separated by >>' "
          "for example 'RANKING: B > A > C'.")
CHAIR = ("You chair a council of AI advisers helping Ziad decide. Below are their independent answers, with "
         "how their peers ranked them (higher score = rated better) and what each picked. Weigh the arguments, "
         "not just the votes; a minority can be right. Write for a voice assistant to read aloud, plain text, "
         "exactly three lines:\nVERDICT: <the recommendation, one sentence>\nWHY: <one or two short sentences>\n"
         "DISSENT: <the strongest disagreement or caveat in one sentence, or 'none'>")


def wants(text):
    """He asked for the council."""
    return bool(TRIGGER.search(text or ""))


def wants_claude(text):
    return bool(WITH_CLAUDE.search(text or ""))


def question_of(text):
    """'Hikari, ask the council whether I should buy a Pi 5 or a Jetson' -> 'should I buy a Pi 5 or a Jetson'."""
    q = _STRIP.sub("", (text or "").strip(), count=1)
    q = re.sub(r"\W*\b(?:with|and|plus|including) claude(?: as (?:the )?(?:chair|judge))?\b\W*", " ", q, flags=re.I)
    q = q.strip(" ,.:;-")
    return q if len(q.split()) >= 2 else ""


# ---------- members ----------

def openai_ask(url, key, model, temperature=None, max_tokens=500, timeout=(5, 25)):
    """A function(messages) -> text for one OpenAI-style chat model."""
    def ask(messages):
        body = {"model": model, "messages": messages, "max_tokens": max_tokens}
        if "gpt-oss" in model or "gemini" in model:
            body["reasoning_effort"] = "low"
        if model.startswith("qwen/"):
            body["reasoning_format"] = "hidden"
        if temperature is not None:
            body["temperature"] = temperature
        r = requests.post(url, json=body, timeout=timeout, headers={"Authorization": "Bearer " + key})
        if r.status_code != 200:
            raise RuntimeError("{} {}".format(r.status_code, r.text[:120]))
        text = (r.json()["choices"][0]["message"].get("content") or "")
        text = re.sub(r"<think>.*?(?:</think>|$)", "", text, flags=re.S | re.I).strip()
        if not text:
            raise RuntimeError("empty reply")
        return text
    return ask


def _fallback_ask(tries):
    """Try each (label, ask) in turn: a member whose first model is rate-limited uses its next one."""
    def ask(messages):
        last = None
        for _, fn in tries:
            try:
                return fn(messages)
            except Exception as e:
                last = e
        raise last or RuntimeError("no model")
    return ask


def members_from_keys(keys, table=None, max_members=None, skip=()):
    """Council members from the API keys he has: [{"name", "model", "ask"}], best first."""
    keys = keys or {}
    max_members = max_members or MAX_MEMBERS
    out = []
    for name, key_name, url, models in (table or TABLE):
        key = keys.get(key_name)
        if not key or name in skip or not models:
            continue
        if "{CLOUDFLARE_ACCOUNT_ID}" in url:  # Cloudflare needs the account id in the address
            if not keys.get("CLOUDFLARE_ACCOUNT_ID"):
                continue
            url = url.replace("{CLOUDFLARE_ACCOUNT_ID}", keys["CLOUDFLARE_ACCOUNT_ID"])
        tries = [(m, openai_ask(url, key, m)) for m in models]
        out.append({"name": name, "model": models[0], "ask": _fallback_ask(tries),
                    "_again": lambda t, url=url, key=key, m=models[0]: openai_ask(url, key, m, temperature=t)})
    out = out[:max_members]
    if out and len(out) < MIN_SEATS:
        best = out[0]
        for i, t in enumerate((0.9, 1.1)[:MIN_SEATS - len(out)]):
            out.append({"name": best["name"] + " (2nd take)" if i == 0 else best["name"] + " (3rd take)",
                        "model": best["model"], "ask": best["_again"](t)})
    for m in out:
        m.pop("_again", None)
    return out


# ---------- parsing ----------

def _field(text, name):
    m = re.search(r"^\W*" + name + r"\s*:\s*(.+)$", text or "", re.I | re.M)
    return m.group(1).strip().strip("*").strip() if m else ""


def pick_of(text):
    return _field(text, "PICK")


def confidence_of(text):
    m = re.search(r"CONFIDENCE\s*:\s*(\d{1,3})", text or "", re.I)
    return min(100, int(m.group(1))) if m else None


def body_of(text):
    """The answer without its PICK / CONFIDENCE lines (and any model naming itself)."""
    lines = [ln for ln in (text or "").splitlines()
             if not re.match(r"^\W*(?:PICK|CONFIDENCE|RANKING)\s*:", ln, re.I)]
    body = "\n".join(lines).strip()
    return re.sub(r"\b(?:as|I am|I'm) (?:an? )?(?:GPT|Gemini|Claude|Qwen|Llama|Mistral|Nemotron)[\w.\- ]*", "", body)


def ranking_of(text, letters):
    """'RANKING: B > A > C' -> ['B', 'A', 'C'] (only letters that were shown, no repeats)."""
    m = None
    for m in re.finditer(r"RANKING\s*:\s*(.+)", text or "", re.I):
        pass
    if not m:
        return []
    out = []
    for ch in re.findall(r"\b([A-Z])\b", m.group(1).upper()):
        if ch in letters and ch not in out:
            out.append(ch)
    return out


def _norm(pick):
    p = re.sub(r"[^a-z0-9 ]", "", (pick or "").lower())
    return re.sub(r"^(?:the |go with |option |choose |pick |buy |get )+", "", p).strip()


def tally(picks):
    """{'Pi 5': 3, 'Jetson': 1}: picks grouped when they're near the same words."""
    groups = []   # [label, norm, count]
    for p in picks:
        n = _norm(p)
        if not n:
            continue
        for g in groups:
            if n == g[1] or n in g[1] or g[1] in n or difflib.SequenceMatcher(None, n, g[1]).ratio() > 0.8:
                g[2] += 1
                break
        else:
            groups.append([p.strip().rstrip("."), n, 1])
    return {g[0]: g[2] for g in sorted(groups, key=lambda g: -g[2])}


# ---------- the meeting ----------

def _parallel(jobs, timeout):
    """Run {key: fn} at once; {key: result or Exception}. Late ones are left out."""
    out = {}
    pool = ThreadPoolExecutor(max_workers=max(1, len(jobs)))
    futures = {pool.submit(fn): k for k, fn in jobs.items()}
    done, _ = _wait(list(futures), timeout=timeout)
    for f in done:
        try:
            out[futures[f]] = f.result()
        except Exception as e:
            out[futures[f]] = e
    pool.shutdown(wait=False)
    return out


def convene(question, members, chair=None, context="", now=None, log=print, rand=None, review=True):
    """Hold the council. members: [{"name", "model", "ask": fn(messages) -> text}]. chair: optional
    {"name", "ask"} (Claude when he asked for it); else the best-ranked free member chairs.
    Returns a dict: question, verdict, why, dissent, votes, scores, members (each answer), chair,
    seconds, spoken (short text to say). Never raises."""
    t0 = time.time()
    rand = rand or random.Random()
    now = now or time.strftime("%A %d %B %Y")
    result = {"question": question, "t": round(t0, 1), "members": [], "votes": {}, "chair": "", "verdict": "",
              "why": "", "dissent": "", "spoken": ""}
    if not members:
        result["spoken"] = "The council can't meet, sir: none of the free models' keys are set up."
        return result
    system = OPINION.format(now=now, context=(" " + context.strip()) if context else "")
    msgs = [{"role": "system", "content": system}, {"role": "user", "content": question}]
    got = _parallel({i: (lambda m=m: m["ask"](msgs)) for i, m in enumerate(members)}, STAGE_TIMEOUT)
    seats = []
    for i, m in enumerate(members):
        r = got.get(i)
        if isinstance(r, str) and r.strip():
            seats.append({"name": m["name"], "model": m.get("model", ""), "answer": r.strip(),
                          "pick": pick_of(r), "confidence": confidence_of(r), "ask": m["ask"], "score": None})
        else:
            log("council: {} left out ({})".format(m["name"], r if r is not None else "too slow"))
    if not seats:
        result["spoken"] = "The council couldn't meet, sir: every model was busy. Try again in a minute."
        return result

    # 2. anonymous peer review: everyone ranks the others, shuffled, with no names
    if review and len(seats) >= 3:
        letters = {}
        jobs = {}
        for i, s in enumerate(seats):
            others = [j for j in range(len(seats)) if j != i]
            rand.shuffle(others)
            shown = {chr(65 + k): j for k, j in enumerate(others)}
            letters[i] = shown
            text = "Question: {}\n\n".format(question) + "\n\n".join(
                "Adviser {}:\n{}".format(L, body_of(seats[j]["answer"])) for L, j in shown.items())
            jobs[i] = (lambda s=s, text=text: s["ask"]([{"role": "system", "content": REVIEW},
                                                        {"role": "user", "content": text}]))
        reviews = _parallel(jobs, STAGE_TIMEOUT)
        points = [[] for _ in seats]
        for i, r in reviews.items():
            if not isinstance(r, str):
                continue
            order = ranking_of(r, set(letters[i]))
            n = len(letters[i])
            for pos, L in enumerate(order):
                points[letters[i][L]].append((n - 1 - pos) / float(max(1, n - 1)))
        for s, p in zip(seats, points):
            s["score"] = round(sum(p) / len(p), 2) if p else None

    votes = tally([s["pick"] for s in seats])
    result["votes"] = votes
    ranked = sorted(seats, key=lambda s: -(s["score"] if s["score"] is not None else -1))

    # 3. the chairman
    brief = "Question: {}\n\n".format(question) + "\n\n".join(
        "Adviser {} (peer score {}, picked {}):\n{}".format(
            k + 1, "n/a" if s["score"] is None else s["score"], s["pick"] or "-", body_of(s["answer"]))
        for k, s in enumerate(ranked))
    if votes:
        brief += "\n\nVotes: " + ", ".join("{}: {}".format(k, v) for k, v in votes.items())
    chairs = ([chair] if chair else []) + [{"name": s["name"], "ask": s["ask"]} for s in ranked[:2]]
    text = None
    for c in chairs:
        r = _parallel({0: lambda c=c: c["ask"]([{"role": "system", "content": CHAIR},
                                                {"role": "user", "content": brief}])},
                      CHAIR_TIMEOUT if c is chair else STAGE_TIMEOUT).get(0)
        if isinstance(r, str) and _field(r, "VERDICT"):
            text, result["chair"] = r, c["name"]
            break
        log("council: chair {} failed ({})".format(c["name"], r if r is not None else "too slow"))
    if text:
        result["verdict"], result["why"] = _field(text, "VERDICT"), _field(text, "WHY")
        d = _field(text, "DISSENT")
        result["dissent"] = "" if re.match(r"^(?:none|n/?a|no dissent)\W*$", d, re.I) else d
    else:  # no chair answered: the best-ranked answer stands
        best = body_of(ranked[0]["answer"])
        result["verdict"] = re.split(r"(?<=[.!?])\s", best, maxsplit=1)[0]
        result["chair"] = "(top-ranked answer)"
    result["members"] = [{k: v for k, v in s.items() if k != "ask"} for s in seats]
    result["seconds"] = round(time.time() - t0, 1)
    result["spoken"] = spoken(result)
    log("council: {} members, chair {}, {} s, votes {}".format(len(seats), result["chair"], result["seconds"], votes))
    return result


VOTE = ("You are one member of a council of AI advisers deciding something for Ziad on his behalf, while he "
        "isn't asked. Be careful: when unsure, choose the safer option. Today is {now}.\n"
        "Reply in under 60 words: your reason first, then a last line 'PICK: <exactly one of: {options}>'.")


def _match(pick, options):
    n = _norm(pick)
    for o in options:
        if n and (_norm(o) == n or _norm(o) in n.split() or _norm(o) in n):
            return o
    return None


def vote(question, options, members, default, need=0.5, min_votes=2, now=None, log=print):
    """A quick council for things Hikari decides on his own (no review, no chair: independent votes).
    An option other than `default` wins only with more than `need` of the votes that came back (need=1.0
    means everyone) and at least `min_votes` votes; otherwise `default` (the safe choice) stands.
    Returns {"choice", "votes": {option: n}, "n", "reasons": [...]}. Never raises."""
    now = now or time.strftime("%A %d %B %Y")
    msgs = [{"role": "system", "content": VOTE.format(now=now, options=" / ".join(options))},
            {"role": "user", "content": question}]
    got = _parallel({i: (lambda m=m: m["ask"](msgs)) for i, m in enumerate(members or [])}, STAGE_TIMEOUT)
    votes, reasons = {o: 0 for o in options}, []
    for r in got.values():
        if not isinstance(r, str):
            continue
        o = _match(pick_of(r), options)
        if o:
            votes[o] += 1
            reasons.append(body_of(r).split("\n")[0][:160])
    n = sum(votes.values())
    choice = default
    if n >= min_votes:
        best = max(options, key=lambda o: (votes[o], o == default))
        share = votes[best] / float(n)
        if best == default or (share > need if need < 1 else votes[best] == n):
            choice = best
    log("council vote: {} -> {} {}".format(question[:80], choice, votes))
    return {"choice": choice, "votes": votes, "n": n, "reasons": reasons}


OFFER = re.compile(r"\bask the council\b[^.?!]*\?", re.I)
_YES = re.compile(r"^\W*(?:(?:hikari|nour)\W+)?(?:yes|yeah|yep|yup|sure|ok(?:ay)?|go ahead|do it|please|"
                  r"go for it|why not|ask them|ask it)\b", re.I)


def offered(reply):
    """Hikari's reply offered the council ("Want me to ask the council?")."""
    return bool(OFFER.search(reply or ""))


def is_yes(text):
    return bool(_YES.search(text or "")) and len((text or "").split()) <= 6


OFFER_HINT = ("If he's torn between real options on a decision that matters, you may end with one short offer: "
              "'Want me to ask the council?' (several AIs weigh in). Not for small or factual questions.")


def spoken(r):
    """Short, for the voice and the OLED: verdict, how many agreed, the dissent."""
    n = len(r.get("members") or [])
    parts = ["The council of {} says: {}".format(n, r.get("verdict") or "nothing clear.")]
    if r.get("why"):
        parts.append(r["why"])
    votes = r.get("votes") or {}
    if votes and n > 1:
        top, count = next(iter(votes.items()))
        parts.append("{} of {} picked {}.".format(count, n, top) if count < n else "All {} agreed.".format(n))
    if r.get("dissent"):
        parts.append("But: " + r["dissent"])
    out = " ".join(p.strip() for p in parts if p)
    return re.sub(r"[*#`_]", "", out)


def detail(r):
    """Plain-text transcript (phone History page, Telegram): each adviser's answer, score and pick."""
    lines = ["Council: " + (r.get("question") or ""), "Chair: " + (r.get("chair") or "-")]
    for s in r.get("members") or []:
        lines.append("")
        head = "{} ({})".format(s.get("name"), s.get("model"))
        if s.get("score") is not None:
            head += " - peer score {}".format(s["score"])
        if s.get("pick"):
            head += " - picked " + s["pick"]
        lines += [head, body_of(s.get("answer"))]
    return "\n".join(lines).strip()


_lock = threading.Lock()


def save(path, r, keep=200):
    """Append one council to a JSON-lines file (newest `keep` kept). Never raises."""
    try:
        line = json.dumps({k: v for k, v in r.items() if k != "spoken"}, ensure_ascii=False)
        with _lock:
            os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
            lines = []
            if os.path.exists(path):
                with open(path, encoding="utf-8") as f:
                    lines = f.readlines()[-(keep - 1):]
            lines.append(line + "\n")
            with open(path + ".tmp", "w", encoding="utf-8") as f:
                f.writelines(lines)
            os.replace(path + ".tmp", path)
    except Exception as e:
        print("[council] couldn't save ({})".format(e))
