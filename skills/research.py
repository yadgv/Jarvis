"""Deep research and shopping research (like Meta's Muse agent), free models only.

"Research the best budget 3D printers", "compare the Pixel 9 and iPhone 16 for
under $900", "plan a weekend in Montreal": the question is split into a few
sub-questions, each one is searched and read by its own worker thread (the
"subagents"), and a free model writes a short report that notes where sources
disagree. The full report with sources is saved to Documents/Research and sent
to his phone; Hikari says the short answer. Runs in the background
(skills/background.py), so he can keep talking.

Never buys anything: shopping research ends at a recommendation and links.
"""
import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor

import requests

from skills import web_search

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Hikari-research/1.0"}
MAX_SUBS = 4
PAGES_PER_SUB = 2
PAGE_CHARS = 3500
_URL = re.compile(r"https?://[^\s\"'<>)]+")


def _complete(system, user, max_tokens=900):
    from brain import llm
    return llm.complete(system, user, max_tokens=max_tokens, small=False, free_only=True)


def _sub_questions(question, mode):
    """3-4 web searches that together answer the question (falls back to the question itself)."""
    extra = (" Include one search for current prices/deals and one for reviews or common complaints."
             if mode == "shopping" else "")
    try:
        text = _complete("You plan web research. Reply with a JSON list of 3 or 4 short web search queries "
                         "that together answer the question. JSON only." + extra, question, 200)
        subs = json.loads(re.search(r"\[.*\]", text, re.S).group(0))
        subs = [str(s).strip() for s in subs if str(s).strip()][:MAX_SUBS]
        if subs:
            return subs
    except Exception as e:  # noqa: BLE001
        print(f"[research] planning failed ({e}); searching the question as is")
    return [question]


def _search(query):
    """[(title, snippet, url)] from DuckDuckGo."""
    out = []
    try:
        if web_search.DDGS:
            for r in web_search.DDGS().text(query, max_results=5) or []:
                out.append((r.get("title", ""), r.get("body", ""), r.get("href", "")))
    except Exception as e:  # noqa: BLE001
        print(f"[research] ddgs failed: {e}")
    if not out:
        try:
            r = requests.post(web_search.HTML_URL, data={"q": query}, headers=web_search.HEADERS, timeout=10)
            r.raise_for_status()
            links = re.findall(r'class="result__a"[^>]*href="([^"]+)"', r.text)
            for (title, snip), link in zip(web_search._search_html(query), links):
                m = re.search(r"uddg=([^&]+)", link)
                if m:
                    from urllib.parse import unquote
                    link = unquote(m.group(1))
                out.append((title, snip, link))
        except Exception as e:  # noqa: BLE001
            print(f"[research] html search failed: {e}")
    return out[:5]


def page_text(url, limit=PAGE_CHARS):
    """Readable text of a page (scripts and tags stripped), capped."""
    r = requests.get(url, headers=UA, timeout=12)
    r.raise_for_status()
    raw = re.sub(r"(?is)<(script|style|nav|footer|header)\b.*?</\1>", " ", r.text[:400000])
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", raw)).strip()[:limit]


def _worker(query):
    """One subagent: search, read the top pages, return notes with sources."""
    hits = _search(query)
    notes = [f"Search: {query}"]
    read = 0
    for title, snip, url in hits:
        notes.append(f"- {title}: {snip} ({url})")
        if read < PAGES_PER_SUB and url.startswith("http"):
            try:
                notes.append(f"  Page {url}: {page_text(url)}")
                read += 1
            except Exception as e:  # noqa: BLE001
                print(f"[research] couldn't read {url}: {e}")
    return "\n".join(notes)


def _folder():
    path = os.path.join(os.path.expanduser("~"), "Documents", "Research")
    os.makedirs(path, exist_ok=True)
    return path


def research(a):
    question = (a.get("question") or a.get("topic") or "").strip()
    if not question:
        return "What should I research?"
    mode = "shopping" if a.get("shopping") or a.get("budget") else "general"
    if a.get("budget"):
        question += f" (budget: {a['budget']})"
    subs = _sub_questions(question, mode)
    with ThreadPoolExecutor(max_workers=len(subs)) as pool:
        found = list(pool.map(_worker, subs))
    material = "\n\n".join(found)[:16000]
    if not material.strip():
        return "I couldn't find anything on that, sir; the searches came back empty."
    how = ("Recommend the best 1-3 options that meet his needs and budget, with rough prices and where to buy. "
           "Never buy anything." if mode == "shopping" else "Answer the question.")
    system = ("You write research reports for Ziad from web notes. " + how + " Where sources disagree, say so "
              "and say which looks more reliable. Cite sources as [n] with a numbered list of URLs at the end. "
              "Start with a line 'SHORT: <one or two spoken sentences with the answer>'. Then the report in "
              "Markdown, under 400 words. Use only the notes; say what's unknown.")
    report = _complete(system, f"Question: {question}\n\nNotes:\n{material}", 1200)
    short = re.search(r"SHORT:\s*(.+)", report)
    spoken = short.group(1).strip() if short else report.split("\n")[0][:300]
    body = re.sub(r"^.*?SHORT:.*?\n", "", report, count=1, flags=re.S).strip() or report
    name = re.sub(r"[^\w\- ]", "", question)[:60].strip() or "research"
    path = os.path.join(_folder(), f"{time.strftime('%Y-%m-%d')} {name}.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"# {question}\n\n{body}\n")
    try:
        import telegram_bot
        telegram_bot.send_file(path, f"Research: {question}"[:200])
    except Exception as e:  # noqa: BLE001
        print(f"[research] couldn't send to phone: {e}")
    return f"{spoken} Full report saved to Documents/Research/{os.path.basename(path)}."


SKILLS = [
    {
        "name": "deep_research",
        "description": (
            "Research a question properly: several searches in parallel, reads the pages, writes a sourced "
            "report (saved to Documents/Research, sent to his phone). Use for 'research...', 'compare...', "
            "'what's the best X', 'plan a trip to...', product/shopping research with a budget. Takes a "
            "minute; for a quick fact use web_search. Never buys anything."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "question": {"type": "string"},
                "shopping": {"type": "boolean", "description": "product research: recommend what to buy"},
                "budget": {"type": "string", "description": "e.g. 'under $300'"},
            },
            "required": ["question"],
        },
        "run": research,
    },
]
