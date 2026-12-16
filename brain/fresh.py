"""Fewer wrong answers on things that change: prices, scores, who holds a job now, release dates,
"latest" anything. Free models answer those from old training data and sound sure. When a question
clearly needs live facts, a web search runs first and the model answers from its results
(like Perplexity / Gemini grounding). Personal questions ("my next class") and things a skill
already covers (weather, news, stocks, time, calendar) are left alone."""
import re

_LIVE = re.compile(
    r"\b(?:latest|newest|most recent|currently|current|right now|these days|as of now|this (?:week|month|season|year)|"
    r"today'?s|tonight'?s|yesterday'?s|last night'?s|last night|tonight|yesterday|"
    r"who won|won the|(?:did|do|does) (?:the )?[\w.'-]+(?: [\w.'-]+){0,3} (?:win|lose|beat|play)|"
    r"who(?:'s| is) (?:winning|playing)|score (?:of|in)|final score|standings|"
    r"price of|how much (?:is|are|does|do) .{2,40} cost|cost of|"
    r"release date|(?:come|came) out|coming out|launch(?:es|ed)? (?:on|in|when)|"
    r"still (?:alive|open|available|running)|open (?:now|today|on)|"
    r"who(?:'s| is) the (?:current |new )?(?:president|prime minister|premier|ceo|leader|mayor|coach|champion|owner)|"
    r"what happened (?:to|with|in|at)|any news (?:on|about)|20(?:2[5-9]|3\d))\b", re.I)
_QUESTION = re.compile(r"\?\s*$|^\W*(?:who|what|when|where|which|is|are|was|were|did|does|do|has|have|how|any|tell me|"
                       r"find out|check)\b", re.I)
# Covered by a skill or about him/Hikari: never a blind web search.
_SKIP = re.compile(
    r"\b(?:my|me|mine|i|i'm|i've|we|our|you|your|yourself|hikari|nour|weather|temperature|rain|snow|forecast|"
    r"time is it|timer|alarm|calendar|schedule|reminder|event|class|homework|stock|shares|bitcoin|crypto|news|"
    r"headlines|volume|battery|song|playing|email|mail|screen|this|that|it)\b", re.I)


# Wave 4 misfires: the words above also show up in questions that don't change. Electric "current",
# sums with a year in them, history ("who won world war 2", "what happened in 1066") and definitions.
_NOT_LIVE = re.compile(
    r"\b(?:current (?:through|in (?:a|the) (?:circuit|wire|resistor)|flow|across|of \d)|"
    r"amps?|volts?|voltage|resistor|resistance|ohms?|circuit|"
    r"history|historical|ancient|century|medieval|world war|ww ?(?:1|2|i|ii)|dinosaurs?|"
    r"(?:in|of|from) (?:1\d{3}|200\d|201\d)|"
    r"mean(?:s|ing)?|definition|define|synonym|spell|how many (?:days|weeks|months|hours|minutes) (?:are )?(?:in|until|till))\b|"
    r"\d\s*(?:%|percent|plus|minus|times|divided|[-+*/x^])\s*(?:of\s+)?\d", re.I)


def needs_search(text: str) -> bool:
    t = (text or "").strip()
    if len(t.split()) < 3 or len(t) > 220:
        return False
    return bool(_QUESTION.search(t) and _LIVE.search(t) and not _SKIP.search(t) and not _NOT_LIVE.search(t))


def query(text: str) -> str:
    t = re.sub(r"^\W*(?:hey |ok |okay )?(?:hikari|nour)\W*", "", text or "", flags=re.I)
    t = re.sub(r"^\W*(?:can you |could you |please )?(?:tell me|find out|check)\s+", "", t, flags=re.I)
    return t.strip(" ?.!")[:150]


NOTE = ("[A web search just ran for this because it's about things that change. Answer from those results, "
        "not from memory; if they don't say, say you couldn't find it. Mention how recent it is when it matters.]\n")
