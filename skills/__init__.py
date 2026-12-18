"""Hikari's skills (tools the language model can call).

Each skill module exposes SKILLS: a list of dicts with
    name, description, parameters (JSON Schema), run(args) -> str
That's provider-neutral: anthropic_tools() and openai_tools() turn it into the
format Claude or an OpenAI-style API (Groq, OpenAI, Ollama...) expects.
"""
import random
import re
import threading

import ui_events

# One module per line, so adding a skill doesn't clash with other changes.
from skills import arduino  # noqa: E402
from skills import briefing  # noqa: E402
from skills import buzz  # noqa: E402
from skills import calendar_events  # noqa: E402
from skills import claude_code  # noqa: E402
from skills import computer  # noqa: E402
from skills import edit_text  # noqa: E402
from skills import email_reader  # noqa: E402
from skills import icloud_calendar  # noqa: E402
from skills import jobs  # noqa: E402
from skills import memory_tools  # noqa: E402
from skills import music  # noqa: E402
from skills import news  # noqa: E402
from skills import pc_control  # noqa: E402
from skills import quick_actions  # noqa: E402
from skills import personality  # noqa: E402
from skills import reminders  # noqa: E402
from skills import screen  # noqa: E402
from skills import stocks  # noqa: E402
from skills import suggestions  # noqa: E402
from skills import system  # noqa: E402
from skills import timers  # noqa: E402
from skills import ui_automation  # noqa: E402
from skills import weather  # noqa: E402
from skills import whiteboard  # noqa: E402
from skills import files  # noqa: E402
from skills import projector_wall  # noqa: E402
from skills import documents  # noqa: E402
from skills import cad  # noqa: E402
from skills import web_search  # noqa: E402
from skills import background  # noqa: E402
from skills import study  # noqa: E402
from skills import clipboard_tools  # noqa: E402
from skills import sticky  # noqa: E402
from skills import calculator  # noqa: E402
from skills import canvas  # noqa: E402
from skills import recap  # noqa: E402
from skills import vocab  # noqa: E402
from skills import language_tools  # noqa: E402
from skills import translate  # noqa: E402
from skills import quran  # noqa: E402
from skills import viewer3d  # noqa: E402
from skills import workspace  # noqa: E402
from skills import sight  # noqa: E402
from skills import browser_bridge  # noqa: E402,F401
from skills import phone  # noqa: E402
from skills import pointer  # noqa: E402
from skills import govee  # noqa: E402
from skills import modes  # noqa: E402
from skills import macros  # noqa: E402
from skills import habits  # noqa: E402
from skills import prayer  # noqa: E402
from skills import lecture_notes  # noqa: E402
from skills import my_files  # noqa: E402
from skills import council  # noqa: E402
from skills import self_upgrade  # noqa: E402
from skills import windows_control  # noqa: E402
from skills import mind_tools  # noqa: E402
from skills import images  # noqa: E402
from skills import research  # noqa: E402
from skills import shopping  # noqa: E402
from skills import deal_finder  # noqa: E402
import deals  # noqa: E402  (deal finder core, shared with the hub)
from skills import goals  # noqa: E402
from skills import camera  # noqa: E402
from skills import layouts  # noqa: E402
from skills import weekly_review  # noqa: E402
from skills import screen_time  # noqa: E402
from skills import video  # noqa: E402
from skills import school  # noqa: E402
from skills import projector  # noqa: E402
from skills import desk  # noqa: E402
from skills import projector_apps  # noqa: E402  (projector desk apps)
from skills import quick_fun  # noqa: E402,F401  (plain commands only, no tools)
import updater  # noqa: E402  (update_hikari, roll_back_update)

MODULES = [
    briefing,
    memory_tools,
    vocab,
    timers,
    reminders,
    jobs,
    suggestions,
    weather,
    news,
    web_search,
    buzz,
    calendar_events,
    email_reader,
    icloud_calendar,
    stocks,
    pc_control,
    quick_actions,
    ui_automation,
    music,
    screen,
    computer,
    claude_code,
    edit_text,
    system,
    arduino,
    whiteboard,
    files,
    documents,
    cad,
    viewer3d,
    workspace,
    sight,
    personality,
    background,
    study,
    clipboard_tools,
    sticky,
    calculator,
    canvas,
    recap,
    phone,
    pointer,
    govee,
    modes,
    macros,
    habits,
    prayer,
    lecture_notes,
    my_files,
    language_tools,
    translate,
    quran,
    updater,
    council,
    self_upgrade,
    windows_control,
    mind_tools,
    images,
    research,
    shopping,
    deal_finder,
    goals,
    camera,
    layouts,
    weekly_review,
    screen_time,
    video,
    school,
    projector,
    desk,
    projector_wall,
    projector_apps,
]
# Counts conversation turns, so a tool can tell "he said yes" (a later turn)
# from the model confirming its own draft in the same turn.
turn = 0
said = (0, None)  # (turn, what he said in it): a held CONFIRM needs a yes from him, not from a job


def new_turn(text=None):
    global turn, said
    turn += 1
    said = (turn, text)


SKILLS = [skill for module in MODULES for skill in module.SKILLS]
from brain import permissions as _permissions  # noqa: E402  (ask-first / never tiers)
for _s in SKILLS:
    _permissions.add_confirm_param(_s)
_BY_NAME = {s["name"]: s for s in SKILLS}
_MODULE_OF = {s["name"]: m.__name__.rsplit(".", 1)[-1] for m in MODULES for s in m.SKILLS}


def register(new_skills):
    """Add tools found at runtime (e.g. from MCP servers). Names already taken are skipped."""
    for s in new_skills:
        if s["name"] not in _BY_NAME:
            SKILLS.append(s)
            _BY_NAME[s["name"]] = s


def anthropic_tools(exclude=()):
    return [
        {"name": s["name"], "description": s["description"], "input_schema": s["parameters"]}
        for s in SKILLS if s["name"] not in exclude
    ]


def _short(text, limit=160):
    """The first sentence of a description, for models with small token limits."""
    first = text.split(". ")[0].rstrip(".") + "."
    return first if len(first) <= limit else first[:limit - 1] + "…"


def openai_tools(exclude=(), short=False):
    return [
        {"type": "function",
         "function": {"name": s["name"], "description": _short(s["description"]) if short else s["description"],
                      "parameters": s["parameters"]}}
        for s in SKILLS if s["name"] not in exclude
    ]


# Tools every turn gets, even on a small model where only the relevant ones are sent.
CORE_TOOLS = ("remember", "forget", "set_timer", "get_weather", "web_search", "shut_down")
_STOP = set("a an the and or for of to in on at by with is are be it its his him he you your your's this that "
            "what when where how do does from into as can i me my please jarvis sir up out".split())


def _words(text):
    import re
    return {w for w in re.findall(r"[a-z]+", text.lower()) if len(w) > 2 and w not in _STOP}


import re as _re
# Anything about drawing or the board goes to Hikari's own whiteboard, never
# Paint or Microsoft Whiteboard through use_computer.
_BOARD = _re.compile(r"\b(white ?board|board|draw|drawing|drawn|diagram|sketch|visuali[sz]e|"
                     r"schematic|wiring|mind ?map|timeline|free[- ]body|forces? diagram|circuit|y ?=|plot|graph (?:of )?(?:y|f|sin|cos|tan|x)|step by step|wire (?:up|it|this|that|a|an|the)|show me how)\b", _re.I)
BOARD_TOOLS = ("show_diagram", "whiteboard_step")


_FILES = _re.compile(r"\b(files?|folders?|downloads|desktop|documents|pictures|organi[sz]e|tidy|sort (?:out )?my|"
                     r"clean (?:up )?my|rename|undo (?:that|it)|spreadsheet|\.(?:txt|csv|pdf|docx?|py|ino)\b|"
                     r"\b(?:make|create|write|save|start) (?:me |up )?(?:a |an |my )?[\w' -]{0,30}?\b(?:note|notes|list|document|doc|"
                     r"script|file|letter|essay|spreadsheet|table|program|sketch)\b|"
                     r"\b(?:find|where(?:'s| is| are)|locate|open) my\b|\bresume\b|\bcv\b)", _re.I)
_DOCS = _re.compile(r"\b(word doc(?:ument)?|docx|power ?point|slides?|slide deck|presentation|excel|spreadsheet|"
                    r"pdf|graph|chart|plot)\b", _re.I)
DOC_TOOLS = ("make_document", "show_chart", "add_deck_images")
_CAD = _re.compile(r"\b(3d|three d|print(?:able)?|printer|openscad|scad|stl|cad|bracket|enclosure|phone stand|"
                   r"mount|model (?:of|for)|taller|shorter|wider|thicker|thinner)\b", _re.I)
CAD_TOOLS = ("make_3d_model", "show_3d_model", "open_in_openscad")
_APPS = _re.compile(r"\b(claude code|(?:build|make|code|write|create) (?:me )?(?:a |an )?(?:little |small |simple |quick )?"
                    r"[\w -]{0,25}?\b(?:app|application|website|web ?page|web ?site|game|tool|program|widget|tracker|"
                    r"calculator|counter|timer app|project)|my [\w -]{1,25} app)\b", _re.I)
# "Any update on the app?" / "what's going on with that app I told you to build": only the real job state
# may answer (the model once invented "skeleton's in place, UI wired" for an app that never started).
APP_STATUS = _re.compile(r"\b(?:(?:any|an|the|get|some|for) (?:update|progress|status|news)|"
                         r"(?:update|progress|status|news) (?:on|with|of|about))\b.{0,25}\b(?:app|build|project|claude)\b|"
                         r"\b(?:how(?:'s| is| are)|what(?:'s| is) (?:going on|happening) with|is|are)\b.{0,25}"
                         r"\b(?:app|build|project)\b.{0,30}\b(?:going|coming|doing|done|ready|finished|build|"
                         r"make|working)\b|\bwhat(?:'s| is) (?:going on|happening) with (?:that|the|my) "
                         r"(?:app|build|project)\b", _re.I)
THINK = _re.compile(r"\b(think (?:really |very |long and )?hard|think (?:it |this |that )?(?:through|properly|deeply)|"
                    r"ask claude|use claude|big brain)\b", _re.I)
_THINK_YES = _re.compile(r"\b(yes|yeah|yep|yup|sure|ok|okay|go ahead|go for it|do it|please|send it|fire away|"
                         r"alright|all right|of course|why not|definitely|absolutely)\b", _re.I)
_THINK_NO = _re.compile(r"\b(no|nope|nah|don't|do not|never mind|nevermind|cancel|forget it|not now|skip it)\b", _re.I)
# "Ask Claude to make me a notes app" is a build for Claude Code (plan_new_app), never a think-hard question:
# think_hard can only reply, it can't write files.
BUILD = _re.compile(r"\b(?:ask|tell|get|have|use) (?:claude|him)(?: code)? to (?:make|build|create|code|program|"
                    r"develop|fix|add|change|update)\b|\bclaude code\b", _re.I)
# Words a cut-off request ends on ("Can you ask Claude to make me a"): ask him to finish, don't send it.
_CUT_OFF = _re.compile(r"\b(?:a|an|the|to|my|your|for|of|and|or|with|about|some|like|make|build|create|write|"
                       r"ask|tell|me a|me an)\W*$", _re.I)
UPGRADE_TOOLS = ("upgrade_yourself", "undo_last_upgrade", "upgrade_status", "cancel_upgrade")
APP_TOOLS = ("plan_new_app", "plan_claude_code_task", "start_claude_code_task", "claude_code_status")
# A tool used last turn that needs another one when he says yes.
FOLLOW_UPS = {"plan_new_app": ("start_claude_code_task",), "plan_claude_code_task": ("start_claude_code_task",),
              "canvas_download": ("canvas_sign_in",), "canvas_courses": ("canvas_sign_in",),
              "canvas_due": ("canvas_sign_in",),
              "quiz_me": ("quiz_next",), "quiz_next": ("quiz_next",)}   # his answer needs quiz_next
FILE_TOOLS = ("make_file", "find_files", "read_file", "open_file", "organize_folder", "file_action", "undo_files")


def mentions_files(text) -> bool:
    return bool(_FILES.search(text or ""))


def mentions_canvas(text) -> bool:
    """His last reply was about Canvas ("you're not signed in; open the sign-in window?"): a "yes"
    needs canvas_sign_in, not screen control."""
    return bool(re.search(r"\bcanvas\b", text or "", re.I))


def mentions_board(text) -> bool:
    return bool(_BOARD.search(text or ""))


_MATHS = re.compile(r"\d\s*[-+*/x^]\s*\d|\b(times|divided|plus|minus|squared|sqrt|square root|percent|"
                    r"convert|how many|calculate|work out|what'?s \d)\b|\d\s*(?:k?N|[kMG]?Pa|kWh?|psi|mm|cm|km|kg|"
                    r"lbs?|ft|°|deg|kelvin|celsius|fahrenheit)\b", re.I)
_CLIP = re.compile(r"\b(copied|clipboard|what i (?:just )?copied|translate|paste)\b", re.I)
_STUDY = re.compile(r"\b(quiz|flash ?cards?|pomodoro|study|studying|revise|revision|focus (?:session|time|mode))\b", re.I)
# "what are you working on", "is it done", "cancel that", "stop the task"
_CANVAS = re.compile(r"\b(canvas|class files|course files|lecture (?:notes|slides|files)|my (?:classes|courses)|"
                     r"due|assignments?|homework|deadlines?)\b", re.I)
CANVAS_TOOLS = ("canvas_setup", "canvas_sign_in", "canvas_courses", "canvas_download", "canvas_due")
_SCREEN = re.compile(r"\b(screen|looking at|this page|this site|web ?page|website|tab|selected|selection|"
                     r"read (?:me )?(?:this|that|it)|error|dialog|inspect|page code|source code|html|the code)\b", re.I)
_VISUAL = re.compile(r"\b(picture|photo|image|video|diagram|chart|graph|drawing|looks? like|colou?rs?|layout|design|"
                     r"screenshot|icon|logo|meme|map)\b", re.I)
_ART = re.compile(r"\b(?:pictures?|pics?|images?|photos?|drawings?|paintings?|wallpapers?|illustrations?|artwork|"
                  r"draw|paint|sketch)\b", re.I)
_EXPLAIN = re.compile(r"\b(explain|help me (?:with|understand|solve)|homework|question \d|this (?:question|problem|"
                      r"equation|error)|what does (?:this|that|it) (?:mean|error)|i don'?t (?:get|understand)|"
                      r"stuck|hint|how do i (?:solve|fix|do) (?:this|that|it)|walk me through)\b", re.I)
_BRIEF = re.compile(r"\b(brief|article|what i have up|i have (?:up|open)|summari[sz]e|summary|outline|tl;?dr|this (?:article|page|pdf|paper|document|doc)|"
                    r"the brief|section \d|sections?|reader|lab manual)\b", re.I)
BRIEF_TOOLS = ("brief_document", "edit_brief", "read_brief", "save_brief_as_word", "view_document")
_RECAP = re.compile(r"\b(what did (?:i|we) do|recap|my day|today so far|what have i (?:done|been doing))\b", re.I)
_NOTES = re.compile(r"\b(?:(?:take|taking|took|stop|start)\s+(?:the\s+|some\s+)?notes|notes\s+(?:on|for|of)\s+"
                    r"(?:this|the|my)\b|(?:end|over)\s+of\s+(?:the\s+)?(?:class|lecture|call|meeting)|"
                    r"summari[sz]e\s+(?:my\s+)?(?:last\s+)?notes|transcri(?:be|pt))", re.I)
_TASKS = re.compile(r"\b(working on|doing|busy|done yet|finished|progress|status|cancel|stop|abort|tasks?|jobs?)\b", re.I)


BRIEF_INTENT = re.compile(
    r"\b(?:brief|breathe|summari[sz]e|sum\s+up|tl;?dr)\s+(?:me\s+on\s+)?(?:this|that|it|the\s+(?:article|page|story|"
    r"pdf|document|doc|paper|post)|what\s+i(?:'m|\s+am)\s+(?:reading|looking\s+at)|what\s+i\s+have\s+(?:up|open))\b"
    r"|\b(?:write|make|create|give|do)\s+(?:me\s+)?(?:a\s+|the\s+)?(?:brief|summary|tl;?dr)\b"
    r"(?!\s+(?:of|on|about|for)\s+(?:my|the|today|this\s+week)\b(?!\s+(?:article|page|story|pdf|document|doc|paper)))",
    re.I)
_BRIEF_EDIT = re.compile(r"\b(?:change|edit|add|remove|shorter|longer|save|read|rewrite|update|fix)\b", re.I)


_SCREEN_REF = re.compile(
    r"\b(?:this|that)\s+(?:article|page|web\s?page|website|site|story|post|pdf|document|doc|paper|tab|thing\s+here|"
    r"lecture|slide\s?deck|chapter|reading|worksheet|lab|handout|textbook)\b|\bthese\s+(?:slides|lecture\s+slides|notes)\b"
    r"|\bon\s+(?:my|the)\s+screen\b|\b(?:i\s+have|i've\s+got|that's)\s+(?:up|open)\b|\barticle\s+(?:here|up)\b"
    r"|\bwhat\s+i(?:'m|\s+am)\s+(?:reading|looking\s+at)\b|\b(?:off|from)\s+(?:of\s+)?my\s+screen\b", re.I)
_SCREEN_FOLLOWUP = re.compile(r"\b(?:it|this|that|the article|the page|on it|about it|from it)\b", re.I)


def screen_intent(text: str) -> bool:
    """He refers to what's on his screen ("make slides on this article", "use what I have up")."""
    return bool(_SCREEN_REF.search(text or ""))


def mentions_screen_followup(text: str) -> bool:
    return bool(_SCREEN_FOLLOWUP.search(text or ""))


_RESTYLE = re.compile(r"\b(?:pretty|prettier|nicer|better[- ]looking|look(?:s)? (?:better|nicer|good)|corporate|"
                      r"professional|theme|style|design|colou?rs?|colou?rful|darker|lighter|sleek|modern|minimal|"
                      r"purple|green|blue|orange|repetitive|boring|plain|bland|same every)\b", re.I)


def restyle_intent(text: str) -> bool:
    """ "Make it prettier", "make it corporate": a new look for the deck he just made, not a new deck."""
    from skills import documents
    t = text or ""
    if not _RESTYLE.search(t) or re.search(r"\b(?:new|another)\s+(?:deck|presentation|slides|document)\b", t, re.I):
        return False
    if POINT_WORDS.search(t) or re.search(r"\b(?:design|themes?|styles?)\s+(?:tab|menu|button|option|pane)\b", t, re.I):
        return False   # "where's the Design tab?" is a place on screen, not a new look
    if re.search(r"\b(?:about|on)\s+(?!it\b|this\b|that\b|them\b|the\s+(?:deck|slides|slideshow))\w", t, re.I):
        return False   # "a corporate deck about cyber security" is a new one
    if not re.search(r"\b(?:it|this|that|them|the\s+(?:deck|slides?|slideshow|presentation|document|doc|powerpoint))\b",
                     t, re.I) and len(t.split()) > 4:
        return False
    return documents.last() is not None or bool(documents.open_office_files())


SCRIPT_INTENT = re.compile(
    r"\b(?:script|speech|speaker\s+notes|presenter\s+notes|talking\s+points|what\s+(?:to|should\s+i|do\s+i)\s+say)\b"
    r".{0,40}\b(?:slides?|slideshow|slide\s*deck|deck|presentation|powerpoint|it|this|that)\b"
    r"|\b(?:slides?|slideshow|deck|presentation|powerpoint)\b.{0,30}\b(?:script|speech|speaker\s+notes)\b", re.I)


def script_intent(text: str) -> bool:
    """ "Make a script for the slideshow", "write me speaker notes for this presentation"."""
    from skills import documents
    if not SCRIPT_INTENT.search(text or "") or re.search(r"\b(?:python|code|bash|powershell|autohotkey)\b", text or "", re.I):
        return False
    return documents.last() is not None or bool(documents.open_office_files()) or \
        bool(re.search(r"\.pptx\b|\b(?:called|named)\b", text or "", re.I))


EMAIL_INTENT = re.compile(
    r"\b(?:any|unread|new|check|read|got|have\s+i\s+got|what(?:'s| is)\s+in)\b.{0,25}\b(?:e-?mails?|inbox|gmail|mail)\b"
    r"|\b(?:e-?mails?|inbox)\b.{0,15}\b(?:today|unread|new)\b", re.I)


def email_intent(text: str) -> bool:
    """ "Any unread emails?", "check my inbox" (not "write an email to...")."""
    t = text or ""
    return bool(EMAIL_INTENT.search(t)) and not re.search(r"\b(?:send|write|reply|draft|forward|compose)\b", t, re.I)


GUIDE_NEXT = re.compile(r"^\W*(?:(?:ok(?:ay)?|alright|right|cool|done|got it|yep|yes)\W*)*(?:next(?: step| one)?|"
                        r"(?:i(?:'ve| have)? )?done(?: that| it)?|what(?:'s| is)? next|what now|then what|go back|"
                        r"(?:show me )?(?:that )?again|repeat that)\W*$", re.I)
POINT_WORDS = re.compile(r"\b(?:where(?:'s| is| are| do i find)|point (?:at|to|out)|show me (?:where|the|which)|"
                         r"which (?:one|button|icon|option)|can't find|how do i|show me how to|walk me through)\b", re.I)


POINTER_TEST = re.compile(
    r"\b(?:(?:show|let) me (?:your|the|jarvis'?s?) (?:own )?(?:pointer|mouse|cursor|arrow)|"
    r"test (?:out )?(?:your|the) (?:pointer|mouse|cursor|arrow)|"
    r"where(?:'s| is) (?:your|the jarvis) (?:pointer|mouse|cursor|arrow)|"
    r"(?:i )?(?:don'?t|do not|can'?t|cannot) (?:even )?see (?:a|your|the) (?:pointer|mouse|cursor|arrow))\b|"
    r"^\W*(?:can|could) you (?:point|show me)(?: (?:to|at|toward|towards))?(?: (?:my|the))?\W*$",
    re.I)
_UI_THING = (r"(?:bar|button|tab|icon|menu|option|box|field|link|settings?|panel|toolbar|ribbon|slider|switch|"
             r"toggle|tool|key|checkbox|dropdown)")
POINT_AT = re.compile(
    r"\b(?:point(?: me)?(?: out)? (?:to|at|towards?|out)|show me where)\s+(?:(?:the|my|your)\s+)?"
    r"(?P<t>[a-z0-9][\w' .&+-]{0,40}?)(?:\s+(?:is|are|on (?:the|my) screen))?\W*$|"
    r"\bwhere(?:'s| is| are| do i find| can i find)\s+(?:the|my)\s+(?P<u>[\w' &+-]{1,40}?\b" + _UI_THING +
    r")(?:\s+(?:is|on (?:the|my) screen))?\W*$", re.I)


def point_target(text: str) -> str:
    """ "Point to the search bar" -> "search bar"; "where's the Design tab?" -> "Design tab"; "" if neither."""
    m = POINT_AT.search(text or "")
    if not m:
        return ""
    t = (m.group("t") or m.group("u") or "").strip(" .'")
    t = re.sub(r"(?:\s+[a-z])+$", "", t, flags=re.I)          # "search bar R": a stray letter from speech
    return "" if t.lower() in ("my", "the", "your", "a", "") else t


HOWTO = re.compile(r"\b(?:(?:can|could|would) you\s+)?(?:show me how(?: to| do i| i can| you)?|walk me through(?: how to)?|"
                   r"guide me(?: through| on how to| to)?|teach me how to|how (?:do|can|would|should) i)"
                   r"\s+(?P<t>.{3,120}?)\W*$", re.I)
_UI_WORDS = re.compile(r"\b(?:vs ?code|visual studio|word|excel|power ?point|chrome|brave|edge|browser|windows|"
                       r"settings?|file explorer|explorer|canvas|discord|spotify|steam|outlook|teams|terminal|"
                       r"project|files?|folders?|tabs?|slides?|buttons?|menus?|windows?|apps?|extensions?|toolbar|"
                       r"ribbon|shortcut|page numbers?|slide numbers?|themes?|fonts?|screen|desktop|taskbar|"
                       r"bookmarks?|downloads?|wi-?fi|bluetooth|display|wallpaper|dark mode|notifications?|"
                       r"repo(?:sitory)?|branch|commit|document|spreadsheet|cells?|columns?|rows?)\b", re.I)
_HERE = re.compile(r"\b(?:this|these|here|on (?:my|the) screen|in (?:it|there))\b", re.I)
_NOT_ON_SCREEN = re.compile(r"\b(?:wire|wiring|circuit|breadboard|solder|draw|diagram|whiteboard|sketch|"
                            r"photosynthesis|works?|equation|solve|integrate|derivative|cook|recipe|tie|pronounce|"
                            r"say|spell|write an? (?:essay|story|poem)|get to|drive)\b", re.I)
USE_POINTER = re.compile(r"\b(?:use|with|using) (?:your|the) (?:pointer|arrow|mouse|cursor)\b|"
                         r"\bpoint me through\b|\bshow me (?:on (?:the|my) screen|with (?:the|your) pointer)\b", re.I)
_last_howto = {"task": "", "at": 0.0}


def guide_intent(text: str) -> str:
    """ "Show me how to make a new file in this project" -> "make a new file in this project": a task to walk
    him through on screen with the pointer. "" for things that aren't on his screen ("how to wire an LED")."""
    import time as _t
    t = (text or "").strip()
    m = HOWTO.search(t)
    task = (m.group("t").strip(" .") if m else "")
    task = re.sub(r"\s+(?:with|using) (?:your|the) (?:pointer|arrow|mouse|cursor)$", "", task, flags=re.I)
    if re.fullmatch(r"(?:do )?(?:it|that|this|them)(?: again)?", task, re.I):
        task = ""                             # "show me how to do it with your pointer": the last how-to
    elif task and not _NOT_ON_SCREEN.search(task):
        _last_howto.update(task=task, at=_t.time())
    if USE_POINTER.search(t):
        if task and not _NOT_ON_SCREEN.search(task):
            return task
        if _last_howto["task"] and _t.time() - _last_howto["at"] < 600:
            return _last_howto["task"]        # "can you use your pointer?" after "how do I..."
        return ""
    if not task or _NOT_ON_SCREEN.search(task):
        return ""
    loose = not re.search(r"\bhow (?:do|can|would|should) i\b", m.group(0), re.I)   # "how do I" needs an app word
    if _UI_WORDS.search(task) or (loose and _HERE.search(task)):
        return task
    return ""


HIDE_POINTER = re.compile(r"\b(?:get rid of|hide|remove|turn off|close|lose|kill|clear|stop showing|"
                          r"put away|take away)\s+(?:the |that |your |this )?(?:pointer|mouse|cursor|arrow|"
                          r"(?:blue |cyan )?ring)\b", re.I)


def hide_pointer_intent(text: str) -> bool:
    """ "Get rid of the mouse", "hide your pointer": take Hikari's pointer overlay down (not his real mouse)."""
    return bool(HIDE_POINTER.search(text or ""))


def pointer_test_intent(text: str) -> bool:
    """ "Show me your pointer", "I don't see a mouse", or a bare "can you point to...?" """
    return bool(POINTER_TEST.search(text or ""))


def route(text: str) -> dict:
    """What's decided before the model sees a request (the model can't get these wrong):
    direct: [(tool, args)] to run straight away; exclude: tools the model mustn't use this turn;
    screen: read his screen first because he said "this article" / "on my screen"."""
    plan = {"direct": [], "exclude": set(), "screen": False, "followup": False}
    t = text or ""
    yes = bool(_THINK_YES.search(t)) and not _THINK_NO.search(t) and "?" not in t and len(t.split()) <= 8
    build = BUILD.search(t) or _APPS.search(t)
    # "Upgrade yourself" (Claude Code changes his code) is never "update yourself" (download the newest version).
    if self_upgrade.cancel_wanted(t):
        plan["direct"].append(("cancel_upgrade", {}))
        plan["exclude"] |= set(UPGRADE_TOOLS) | {"update_hikari", "roll_back_update"}
        return plan
    if self_upgrade.UNDO.search(t):
        plan["direct"].append(("undo_last_upgrade", {}))
        plan["exclude"] |= set(UPGRADE_TOOLS) | {"update_hikari", "roll_back_update"}
        return plan
    if self_upgrade.STATUS.search(t):
        plan["direct"].append(("upgrade_status", {}))
        plan["exclude"] |= set(UPGRADE_TOOLS) | {"update_hikari"}
        return plan
    if self_upgrade.UPGRADE.search(t):
        claude_code.drop_think()
        plan["direct"].append(("upgrade_yourself", {"details": t}))
        plan["exclude"] |= set(UPGRADE_TOOLS) | {"update_hikari", "think_hard"}
        return plan
    if council.council.wants(t):
        # "Ask the council ...": several free models decide (Claude chairs only if he says so)
        claude_code.drop_think()
        plan["direct"].append(("ask_council", {"question": t}))
        plan["exclude"] |= {"ask_council", "think_hard"}
    elif THINK.search(t) or build:
        # A new request replaces whatever was waiting for his yes (a stale "yes" once ran the old question).
        claude_code.drop_think()
        plan["exclude"].add("think_hard")
        if _CUT_OFF.search(t):
            plan["exclude"] |= set(APP_TOOLS)
            plan["note"] = ("[His words got cut off mid-sentence. Ask him in one short sentence to finish what he "
                            "wanted. Don't call a tool and don't send anything to Claude yet.]\n")
        elif not build:
            # "Think hard about X": never let a free model just answer it (it did, on the hub)
            plan["direct"].append(("think_hard", {"question": t}))
    elif claude_code.think_waiting():
        # His answer to "Shall I think hard on that with Claude?" is handled here, never by the model.
        if yes:
            plan["direct"].append(("think_hard", {"confirmed": True}))
        elif _THINK_NO.search(t) or "?" not in t:
            claude_code.drop_think()   # a no, or something new: forget it
        plan["exclude"].add("think_hard")
    elif claude_code.draft_waiting():
        # His yes to "Want me to start the notes app?" starts the Claude Code job (it can write files).
        if yes:
            plan["direct"].append(("start_claude_code_task", {}))
            plan["exclude"] |= {"start_claude_code_task", "think_hard"}
        elif _THINK_NO.search(t):
            claude_code.drop_draft()
    if APP_STATUS.search(t) and not BUILD.search(t):
        plan["direct"].append(("claude_code_status", {}))
        plan["exclude"].add("claude_code_status")
    if weekly_review.WEEK.search(t):
        plan["direct"].append(("weekly_review", {}))   # "plan my week": the whole week, not just today
        plan["exclude"] |= {"weekly_review", "daily_briefing"}
    deal = deals.wants(text)
    if deal:  # "find me a deal on X" / "find this" (camera): search, links to his phone, then offer to open
        plan["direct"].append(("find_deals", {"item": deal[0], "use_camera": deal[1],
                                              "budget": str(deals.budget_of(text) or "")}))
        plan["exclude"] |= {"find_deals", "open_deal_links", "look_with_camera", "send_to_phone", "watch_price",
                            "test_phone_alerts"}
    elif yes and deal_finder.offer_waiting():  # his yes to "Want me to open them on the PC?"
        plan["direct"].append(("open_deal_links", {}))
        plan["exclude"] |= {"open_deal_links", "find_deals"}
    elif phone_test_intent(text):
        plan["direct"].append(("test_phone_alerts", {}))
        plan["exclude"].add("test_phone_alerts")
    elif phone_send_intent(text):
        plan["direct"].append(("send_to_phone", {"request": text or ""}))
        plan["exclude"] |= {"send_to_phone", "test_phone_alerts"}
    if restyle_intent(text):
        plan["exclude"] |= {"make_document", "restyle_document"}   # a new look, never a new deck
        plan["direct"].append(("restyle_document", {"style": text or ""}))
    elif script_intent(text):
        plan["direct"].append(("write_script", {"details": text or ""}))
        plan["exclude"] |= {"write_script", "make_document", "make_file"}
    task = guide_intent(text)
    target = "" if task else point_target(text)
    if hide_pointer_intent(text):
        plan["direct"].append(("hide_pointer", {}))
        plan["exclude"] |= {"hide_pointer", "test_pointer", "point_at", "show_me_how", "use_computer"}
    elif task:
        # Walk him through it with the pointer, never just a list of steps (or doing it for him, or a new file)
        plan["direct"].append(("show_me_how", {"task": task}))
        plan["exclude"] |= {"test_pointer", "point_at", "show_me_how", "show_diagram", "whiteboard_step",
                            "make_file", "use_computer"}
    elif target:
        plan["direct"].append(("point_at", {"target": target}))
        plan["exclude"] |= {"test_pointer", "point_at", "show_me_how"}
    elif pointer_test_intent(text):
        plan["direct"].append(("test_pointer", {}))
        plan["exclude"] |= {"test_pointer", "point_at"}
    if not pointer.guide_active():
        plan["exclude"] |= {"guide_next", "guide_back"}       # "go back to your own" isn't a guide step
    elif GUIDE_NEXT.match(text or ""):
        plan["direct"].append(("guide_back" if re.search(r"\b(?:back|again|repeat)\b", text or "", re.I)
                               else "guide_next", {}))
        plan["exclude"] |= {"guide_next", "guide_back", "whiteboard_step"}
    if email_intent(text):
        plan["direct"].append(("check_email", {}))
        plan["exclude"].add("check_email")
    searching = re.search(r"\b(?:search|look (?:\w+ )?up|google|online|on the web|internet)\b", text or "", re.I)
    if brief_intent(text):
        plan["direct"].append(("brief_document", {"source": ""}))
        plan["exclude"] |= {"brief_document", "web_search", "look_at_screen"}   # it's already being read
    elif screen_intent(text):
        plan["screen"] = True
        if not searching:
            plan["exclude"].add("web_search")     # "this" is on his screen, not on the web
    elif sight.recent() and mentions_screen_followup(text) and not searching:
        plan["followup"] = True                   # "now make slides on it": the page he just had read
        plan["exclude"].add("web_search")
    return plan


PHONE_SEND = re.compile(r"\b(?:send|forward|text|put|share)\b.{0,60}\b(?:to|on) my (?:phone|telegram|cell|mobile)\b|"
                        r"\b(?:text|message) me\b.{0,40}\b(?:link|it|that|this|the)\b", re.I)


def phone_send_intent(text: str) -> bool:
    """ "Send this link to my phone", "text me the link", "put the slides on my phone". Not a test."""
    if re.search(r"\bsend (?:me )?(?:a |an )?(?:message|text|something|notification)\s+(?:to|on) my \w+\W*$",
                 text or "", re.I):
        return False      # nothing named to send: the model asks what (or what to write)
    if not re.search(r"\b(?:link|url|address|page|site|tab|slides?|deck|presentation|powerpoint|script|document|"
                     r"doc|brief|summary|file|pdf|screen|this|that|it|them|those|deals?|links)\b", text or "", re.I):
        return False      # "send my shopping list...": the model writes the words itself
    return bool(PHONE_SEND.search(text or "")) and not phone_test_intent(text)


def phone_test_intent(text: str) -> bool:
    """ "Test my phone notifications", "send a test alert to my phone"."""
    return bool(re.search(r"\btest\w*\b.{0,25}\b(?:phone|notifications?|alerts?|telegram|call)\b", text or "", re.I))


def brief_intent(text: str) -> bool:
    """He wants what's on his screen briefed ("brief this article", "write me a brief")."""
    t = text or ""
    if not BRIEF_INTENT.search(t) or re.search(r"https?://|\.(?:pdf|docx?|pptx|txt|md)\b", t, re.I):
        return False
    if _BRIEF_EDIT.search(t):
        with workspace._lock:
            if workspace._ws.get("doc"):
                return False   # a brief is open: he's asking to change it (edit_brief)
    return True


_CONTROL = re.compile(r"\b(?:click|double.click|right.click|press|tap|type (?:in|into)|fill (?:in|out)|form|button|scroll|"
                      r"drag|cart|checkout|log ?in|sign ?in|go to|navigate|select|tick|uncheck|submit|use my (?:computer|pc)|"
                      r"for me on (?:the|my) (?:computer|pc|screen))\b", re.I)


_ARABIC = re.compile(r"[\u0620-\u064a]")
# Wider PC and account control (skills/windows_control.py, email/calendar actions).
PC_WORDS = [
    (re.compile(r"\b(?:windows?|minimi[sz]e|maximi[sz]e|snap|switch to|bring up|other (?:monitor|screen)|"
                r"next (?:monitor|screen)|show (?:the )?desktop)\b", re.I), ("window_control",)),
    (re.compile(r"\b(?:close|quit|kill|exit|force close)\b|\brunning apps?\b|what'?s running", re.I),
     ("close_app", "window_control")),
    (re.compile(r"\b(?:shut ?down|restart|reboot|sleep|hibernate|sign out|log ?off|log out)\b.*\b(?:pc|computer|"
                r"laptop|machine)\b|\b(?:pc|computer|laptop)\b.*\b(?:shut ?down|restart|reboot|sleep|hibernate)\b|"
                r"cancel (?:the )?shut ?down|"
                # "Pc off", "turn the PC off in 30 mins", "switch off my computer" (log, Dec 14: faked it)
                r"\b(?:pc|computer|laptop)\s+off\b|\b(?:turn|switch|power|shut)\s+off\s+(?:the |my )?(?:pc|computer|laptop)\b",
                re.I), ("pc_power",)),
    (re.compile(r"\b(?:wi-?fi|bluetooth)\b", re.I), ("wifi_bluetooth",)),
    (re.compile(r"\b(?:battery|disk|storage|space left|cpu|ram|memory usage|slow|uptime)\b", re.I),
     ("pc_status", "close_app")),
    (re.compile(r"\b(?:recycle bin|trash can)\b", re.I), ("empty_recycle_bin",)),
    (re.compile(r"\bscreen ?shot\b", re.I), ("take_screenshot",)),
    (re.compile(r"\b(?:layouts?|setup|where was i|what was i (?:doing|working on)|last session|pick up where)\b",
                re.I), ("window_layout", "where_was_i")),
    (re.compile(r"\b(?:copied (?:earlier|before|last)|clipboard history|(?:last|earlier|older) (?:things? )?i copied|"
                r"second.last|copy (?:back|again))\b", re.I), ("clipboard_history",)),
    (re.compile(r"\b(?:weekly review|review (?:my|the|this) week|how (?:did|was) my week|my week (?:go|went))\b",
                re.I), ("weekly_review",)),
    (re.compile(r"\bscreen ?time\b|\bhow (?:long|much time|many hours)\b.*\b(?:on|in|using)\b|"
                r"\btime (?:i )?(?:spend|spent|wasted?) on\b|\b(?:limit|cap)\b.*\b(?:a|per|each) day\b", re.I),
     ("screen_time", "screen_limit")),
    (re.compile(r"\b(?:next time|when(?:ever)?|once) i (?:open|start|launch|go (?:on|to)|get on|am on|'m on)\b",
                re.I), ("app_reminder",)),
    (re.compile(r"\b(?:exams?|midterms?|finals?|tests?|quiz(?:zes)?)\b.*\b(?:when|next|until|coming|left|upcoming)\b|"
                r"\b(?:when|next|until|upcoming)\b.*\b(?:exams?|midterms?|finals?|tests?|quiz(?:zes)?)\b", re.I),
     ("exam_countdown",)),
    (re.compile(r"\bhow (?:much|long|many hours) (?:did |have )?i (?:study|studied|focus|focused)\b|"
                r"\bstudy (?:time|stats)\b", re.I), ("study_stats",)),
    # "Loop the video", "put it on repeat", "skip 30 seconds", "play it at 1.5x" (Dec 15 log: no tool, so a
    # free model just said it was looping).
    (re.compile(r"\b(?:loop|looping|on repeat|repeat (?:the|this|it)|replay)\b|\b(?:skip|go back|rewind|fast ?forward|"
                r"jump to)\b.*\b(?:seconds?|secs?|minutes?|mins?|\d+:\d\d)\b|\b(?:playback )?speed\b|"
                r"\b\d(?:\.\d+)?x speed\b|\bat \d(?:\.\d+)?x\b|\b(?:video|lecture|clip)\b.*\b(?:from the start|"
                r"start over|restart)\b", re.I), ("video_control",)),
    # "Add images to the presentation" (Dec 10 log: "pulling in images now" with no tool).
    (re.compile(r"\b(?:add|put|insert|include|pull in|stick)\b.*\b(?:images?|pictures?|photos?|pics?|visuals?)\b.*"
                r"\b(?:slides?|deck|presentation|powerpoint|ppt)\b|\b(?:slides?|deck|presentation|powerpoint)\b.*"
                r"\b(?:needs?|with|more) (?:some )?(?:images?|pictures?|photos?|visuals?)\b", re.I), ("add_deck_images",)),
    (re.compile(r"\bfocus (?:mode|session|time)\b|\bhelp me (?:focus|stay focused)\b|\block (?:me )?in\b", re.I),
     ("start_focus", "stop_focus", "focus_status")),
    (re.compile(r"\b(?:app|site) reminders?\b|\breminders? (?:for|when) (?:i )?(?:open|am on)\b|"
                r"\b(?:every ?time|whenever) i (?:open|start|launch|go on|get on)\b", re.I),
     ("app_reminder", "list_app_reminders")),
    (re.compile(r"\b(?:install|uninstall|winget|updates? (?:my|all|the) (?:apps|programs))\b", re.I),
     ("manage_apps",)),
    (re.compile(r"\b(?:permissions?|allowed to|without asking|ask (?:me )?(?:first|before))\b", re.I),
     ("my_permissions",)),
    (re.compile(r"\b(?:e-?mails?|mail|inbox|gmail)\b", re.I), ("email_action", "send_email", "check_email")),
    (re.compile(r"\b(?:move|reschedule|push|postpone|shift)\b.*\b(?:event|meeting|appointment|class|calendar)\b",
                re.I), ("move_calendar_event",)),
]

ARABIC_TOOLS = ("set_language", "translate", "quran_read", "quran_search", "quran_play", "quran_stop", "play_music", "media", "set_volume", "set_reminder", "get_calendar_events",
                "get_prayer_times", "open_app", "open_website", "set_alarm", "get_news", "pomodoro", "quiz_me")


# "What did my Thermo notes say about...", "check my slides for...", "according to my syllabus".
MY_FILES = re.compile(r"\b(?:my|the)\s+(?:\w+\s+){0,3}(?:notes?|files?|slides?|syllabus|lectures?|readings?|"
                      r"textbook|handouts?|documents?|pdfs?)\b.{0,40}\b(?:say|said|says|about|on|mention\w*|cover\w*|for)\b|"
                      r"\b(?:according to|check|search|in|from) (?:my|the) (?:\w+\s+){0,3}(?:notes?|files?|slides?|"
                      r"syllabus|lectures?)\b|\b(?:re-?index|rescan) my files\b", re.I)


def pick_tools(text, limit=12, exclude=()):
    """Names of the tools that look relevant to what he said (plus CORE_TOOLS),
    so a model with a small token budget isn't sent all of them. Scores each
    tool by the words its name and description share with the request."""
    said = _words(text)
    scored = []
    for s in SKILLS:
        if s["name"] in exclude:
            continue
        name_words = set(s["name"].split("_"))
        score = 3 * len(said & name_words) + len(said & _words(s["description"]))
        if score:
            scored.append((score, s["name"]))
    scored.sort(key=lambda x: -x[0])
    keep = {n for _, n in scored[:limit]}
    if mentions_board(text):
        keep |= set(BOARD_TOOLS)
    if mentions_files(text):
        keep |= set(FILE_TOOLS)
    if _APPS.search(text or ""):
        keep |= set(APP_TOOLS)
    if THINK.search(text or ""):
        keep.add("think_hard")
    if _CAD.search(text or ""):
        keep |= set(CAD_TOOLS)
    if _DOCS.search(text or ""):
        keep |= set(DOC_TOOLS) | {"find_files", "read_file"}
    if _MATHS.search(text or ""):
        keep.add("calculate")
    if _CLIP.search(text or ""):
        keep |= {"read_clipboard", "copy_to_clipboard"}
    if _STUDY.search(text or ""):
        keep |= {"quiz_me", "quiz_next", "pomodoro", "find_files", "add_flashcard"}
    try:
        from skills import study
        if study._quiz["cards"]:
            keep.add("quiz_next")          # a quiz is running: whatever he says may be his answer
    except Exception:
        pass
    if _CANVAS.search(text or ""):
        keep |= set(CANVAS_TOOLS)
    if MY_FILES.search(text or ""):
        keep |= {"search_my_files", "reindex_my_files"}
    if re.search(r"\b(?:test|try)\b.*\b(?:phone|call|telegram|alerts?)\b", text or "", re.I):
        keep.add("test_phone_alerts")
    if POINT_WORDS.search(text or ""):
        keep |= {"point_at", "show_me_how"}
    if re.search(r"\b(?:translat\w*|in arabic|in english|arabic for|english for|say .+ in arabic|mean in)\b",
                 text or "", re.I):
        keep.add("translate")
    if re.search(r"\b(?:quran|qur'?an|koran|surah?|surat|ayah?|ayat|ayatul|kursi|tafsir|recit\w*|alafasy|mishary)\b"
                 r"|سورة|سوره|آية|اية|ايات|آيات|القرآن|القران|قرآن|الكرسي", text or "", re.I):
        keep |= {"quran_read", "quran_search", "quran_play", "quran_stop"}
    if _ARABIC.search(text or ""):
        # Arabic shares no words with the (English) tool descriptions: offer the everyday ones.
        keep |= {n for n in ARABIC_TOOLS if n in _BY_NAME and n not in exclude}
    if re.search(r"\b(?:pointer|mouse|cursor|arrow|point)\b", text or "", re.I):
        keep |= {"point_at", "test_pointer", "hide_pointer"}
    if pointer.guide_active():
        keep |= {"guide_next", "guide_back", "hide_pointer"}
    if restyle_intent(text):
        keep.add("restyle_document")
        keep.discard("make_document")
    if re.search(r"\b(?:split|side by side|next to each other|half (?:the|my) screen|snap)\b", text or "", re.I):
        keep.add("split_screen")
    if screen_intent(text):
        keep |= {"read_screen", "make_document", "quiz_me"}
    if _SCREEN.search(text or "") or _BRIEF.search(text or ""):
        keep.add("read_screen")
    if _EXPLAIN.search(text or ""):
        keep.add("explain_screen")    # tutor: free text first, picture only when there's no text
    if _CONTROL.search(text or ""):
        keep.add("use_computer")      # clicking and typing for him (cheap tiers first, Claude only if needed)
    if _ART.search(text or ""):
        keep.add("make_image")        # "draw a cat" also hits the whiteboard words: offer both
    if _VISUAL.search(text or ""):
        keep.add("look_at_screen")    # paid: only for pictures and looks, never plain text
    else:
        keep.discard("look_at_screen")
    if _BRIEF.search(text or ""):
        keep |= set(BRIEF_TOOLS)
    if _RECAP.search(text or ""):
        keep.add("daily_recap")
    if _TASKS.search(text or "") and background.active():
        keep |= {"list_tasks", "cancel_task"}
    if _NOTES.search(text or ""):
        keep |= {"start_notes", "stop_notes", "summarize_notes", "notes_status"}
    if re.search(r"\b(?:lights?|bulb|govee|lamp)\b", text or "", re.I):
        keep.add("light")
    for pattern, tools in PC_WORDS:
        if pattern.search(text or ""):
            keep |= {t for t in tools if t in _BY_NAME}
    keep |= _permissions.pending_names()   # a held CONFIRM: his "yes" must reach the same tool
    keep -= set(exclude)
    return keep | {n for n in CORE_TOOLS if n in _BY_NAME and n not in exclude}


# ---------- spoken progress ----------
# Long tools shouldn't leave him in silence (idea from OpenLive's narrated
# progress). main.py sets a handler for the thread running a spoken turn; a
# tool that runs longer than PROGRESS_AFTER gets a short filler line, and any
# tool can narrate its own steps with skills.progress("Opening Chrome now.").
PROGRESS_AFTER = 2.5
PROGRESS_EVERY = 25.0
# Several ways to say each, picked at random (never the same line twice running) so he
# doesn't sound like a recording. Short, no facts: just an acknowledgement.
FILLERS = {
    "use_computer": ("On it, sir.", "Right, working on it.", "Give me a moment with that."),
    "look_at_screen": ("Having a look, sir.", "Let's see.", "Hmm, let me look."),
    "read_screen": ("Having a look, sir.", "Let's see what it says.", "Reading it now."),
    "explain_screen": ("Let me take a look, sir.", "Hmm, one sec.", "Right, let's see."),
    "whats_the_buzz": ("Seeing what people are saying, sir.", "Let's see what the internet thinks."),
    "web_search": ("Searching now, sir.", "Let me look that up.", "One sec, checking."),
    "find_files": ("Looking through your files, sir.", "Digging through your files."),
    "organize_folder": ("Going through the folder, sir.", "Right, tidying up."),
    "make_document": ("Writing it up now, sir.", "On it, give me a minute."),
    "check_email": ("Checking your email, sir.", "Let's see what's come in."),
    "daily_briefing": ("Pulling that together, sir.", "Right, let me gather that."),
    "weekly_review": ("Looking over your week, sir.", "Right, let's see the week."),
    "show_diagram": ("Drawing that up for you, sir.", "Sketching it now."),
    "canvas_download": ("Fetching your class files from Canvas, sir.", "Grabbing your class files."),
    "brief_document": ("Reading it now, sir.", "Let me read through it."),
    "edit_brief": ("Changing that now, sir.", "Right, fixing that."),
}
DEFAULT_FILLERS = ("One moment, sir.", "One sec, sir.", "Hmm, just a moment.", "Bear with me.")
STILL_WORKING = ("Still working on it, sir.", "Nearly there.", "Still on it, bear with me.")
_last_filler = [""]


def _pick(lines) -> str:
    """A random line, not the one said last time."""
    choices = [x for x in lines if x != _last_filler[0]] or list(lines)
    _last_filler[0] = random.choice(choices)
    return _last_filler[0]


_local = threading.local()


def set_progress_handler(handler):
    """handler(text) speaks a short line now; None turns it off (for this thread)."""
    _local.handler = handler


def progress(text: str):
    """Say a short progress line, if this turn is being spoken."""
    handler = getattr(_local, "handler", None)
    if handler and text:
        try:
            handler(text)
        except Exception as e:
            print(f"[progress] {e}")


def _watch_progress(name, done, handler):
    if done.wait(PROGRESS_AFTER):
        return
    handler(_pick(FILLERS.get(name, DEFAULT_FILLERS)))
    while not done.wait(PROGRESS_EVERY):
        handler(_pick(STILL_WORKING))


# Tools whose results are our own words, not outside content (skip the injection scan).
TRUSTED_RESULTS = {"set_timer", "set_alarm", "list_timers", "cancel_timer", "set_reminder", "list_reminders",
                   "cancel_reminder", "remember", "forget", "get_settings", "change_setting", "list_jobs",
                   "try_offline_voice"}


def _guard():
    """This thread's loop guard, fresh for each conversation turn."""
    from brain.safety import LoopGuard
    g = getattr(_local, "guard", None)
    if g is None or getattr(_local, "guard_turn", None) != turn:
        g = _local.guard = LoopGuard()
        _local.guard_turn = turn
    return g


# Tools that can't work without the internet; offline they say so at once
# instead of waiting on a timeout.
NEEDS_INTERNET = {"get_weather", "get_news", "web_search", "whats_the_buzz", "get_calendar_events",
                  "check_email", "reply_email", "add_calendar_event", "delete_calendar_event", "stock_price", "look_at_screen",
                  "use_computer", "plan_claude_code_task", "start_claude_code_task", "plan_new_app", "edit_selected_text",
                  "daily_briefing", "weekly_review", "open_website", "show_diagram", "make_document", "make_3d_model",
                  "brief_document", "edit_brief"}


# What the chip next to the orb says while a tool runs. Quick lookups
# (time, timers, memory) show nothing: a chip that flashes is just noise.
TASK_LABELS = {
    "open_app": "Opening {name}", "open_website": "Opening {url}", "open_file": "Opening the file", "open_folder": "Opening {folder}",
    "use_computer": "Working on the screen", "look_at_screen": "Looking at the screen", "read_screen": "Reading the screen", "explain_screen": "Explaining the screen",
    "web_search": "Searching the web", "get_weather": "Checking the weather", "get_news": "Getting the news",
    "check_email": "Checking email", "get_calendar_events": "Checking the calendar",
    "show_diagram": "Drawing on the whiteboard", "make_document": "Making the document",
    "make_3d_model": "Designing the 3D part", "organize_folder": "Sorting {folder}", "play_music": "Starting the music", "daily_briefing": "Getting your briefing", "weekly_review": "Planning your week",
    "plan_new_app": "Planning the app", "start_claude_code_task": "Starting Claude Code",
    "think_hard": "Thinking hard",
    "brief_document": "Writing the brief", "edit_brief": "Editing the brief",
}


def task_label(name: str, args: dict) -> str:
    label = TASK_LABELS.get(name)
    if not label:
        return ""
    fields = {k: str(v)[:28] for k, v in (args or {}).items() if isinstance(v, (str, int, float))}
    try:
        label = label.format(**fields)
    except (KeyError, IndexError):
        label = re.sub(r" ?\{\w+\}", "", label)
    return label + "..."


def run(name: str, args: dict) -> str:
    skill = _BY_NAME.get(name)
    if skill is None:
        return f"Unknown tool {name}."
    if modes.blocks_tool(_MODULE_OF.get(name, "")):
        return ("Game mode is on, so no windows: answer out loud instead. "
                "If he really wants it on screen, he can say 'game mode off'.")
    if name in NEEDS_INTERNET:
        from brain import network
        if not network.online():
            return f"The internet is down, so {name} can't work right now. Tell him briefly."
    verdict, note = _guard().check(name, args)
    if verdict == "block":
        return note
    held = _permissions.gate(name, skill, args, turn, said[1] if said[0] == turn else "")
    if held:
        print(f"[permissions] {name}: {held[:120]}")
        return held
    try:
        from brain import usage
        usage.tool(name)  # per-tool counts for the Stats page (which skills are really used)
    except Exception:
        pass
    label = task_label(name, args)
    handler = getattr(_local, "handler", None)
    if background.wants(name, args or {}, live=handler is not None):
        # A long job: it runs on its own thread and he can talk to Hikari meanwhile.
        return background.start(name, args or {}, lambda a: _call(skill, name, a), label) + note
    done = threading.Event()
    if handler:
        threading.Thread(target=_watch_progress, args=(name, done, handler), daemon=True).start()
    ok = False
    if label:
        ui_events.task(label)
    try:
        result = _call(skill, name, args)
        ok = True
        return result + note
    except Exception as e:
        print(f"[tool] {name} failed: {e}")
        return f"The {name} tool failed: {e}"
    finally:
        done.set()
        if label:
            ui_events.task_done(ok)


def _call(skill, name, args):
    from brain import safety
    print(f"[tool] {name} {args}")
    result = str(skill["run"](args or {}))
    print(f"[tool] -> {result[:150].replace(chr(10), ' | ')}")
    if name not in TRUSTED_RESULTS:
        result = safety.guard_content(result, name)
    return result
