"""Sums and unit conversions the hub answers itself: instant, and they work with no internet.

  "what's 12 times 7"            -> "12 times 7 is 84, sir."
  "15 percent of 80"             -> "15 percent of 80 is 12, sir."
  "square root of 81"            -> "The square root of 81 is 9, sir."
  "convert 5 miles to km"        -> "5 miles is 8.05 kilometres, sir."
  "what's 70 fahrenheit in celsius" -> "70 Fahrenheit is 21.1 Celsius, sir."

Only whole sentences that are clearly a sum or a conversion; anything else returns None so the brain answers.
Python 3.8, stdlib only. Arithmetic goes through a tiny AST walker (no eval)."""
import ast
import math
import operator
import re

_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.Pow: operator.pow, ast.Mod: operator.mod, ast.USub: operator.neg, ast.UAdd: operator.pos}

_WORDS = [(r"\bmultiplied by\b|\btimes\b|\bx\b|×", "*"), (r"\bdivided by\b|\bover\b|÷", "/"),
          (r"\bplus\b|\band\b", "+"), (r"\bminus\b|\btake away\b", "-"), (r"\bsquared\b", "**2"),
          (r"\bcubed\b", "**3"), (r"\bto the power of\b", "**")]

_LEAD = re.compile(r"^(?:hey |ok |okay )?(?:(?:hikari|nour|jarvis),? )?(?:what(?:'s| is) |whats |calculate |"
                   r"compute |how much is |work out )?", re.I)

# unit -> (kind, factor to the base unit). Temperatures are handled on their own.
_UNITS = {
    "km": ("len", 1000.0), "kilometre": ("len", 1000.0), "kilometer": ("len", 1000.0),
    "m": ("len", 1.0), "metre": ("len", 1.0), "meter": ("len", 1.0),
    "cm": ("len", 0.01), "centimetre": ("len", 0.01), "centimeter": ("len", 0.01),
    "mm": ("len", 0.001), "millimetre": ("len", 0.001), "millimeter": ("len", 0.001),
    "mile": ("len", 1609.344), "mi": ("len", 1609.344), "yard": ("len", 0.9144),
    "foot": ("len", 0.3048), "feet": ("len", 0.3048), "ft": ("len", 0.3048),
    "inch": ("len", 0.0254), "inches": ("len", 0.0254), "in": ("len", 0.0254),
    "kg": ("mass", 1.0), "kilo": ("mass", 1.0), "kilogram": ("mass", 1.0), "g": ("mass", 0.001),
    "gram": ("mass", 0.001), "lb": ("mass", 0.45359237), "lbs": ("mass", 0.45359237),
    "pound": ("mass", 0.45359237), "ounce": ("mass", 0.028349523), "oz": ("mass", 0.028349523),
    "l": ("vol", 1.0), "litre": ("vol", 1.0), "liter": ("vol", 1.0), "ml": ("vol", 0.001),
    "millilitre": ("vol", 0.001), "milliliter": ("vol", 0.001), "gallon": ("vol", 3.785411784),
    "cup": ("vol", 0.2365882365),
    "kmh": ("speed", 1.0), "km/h": ("speed", 1.0), "kph": ("speed", 1.0),
    "mph": ("speed", 1.609344),
}
_NAMES = {"km": "kilometres", "m": "metres", "cm": "centimetres", "mm": "millimetres", "mi": "miles",
          "ft": "feet", "in": "inches", "kg": "kilograms", "kilo": "kilograms", "g": "grams", "lb": "pounds",
          "lbs": "pounds", "oz": "ounces", "l": "litres", "ml": "millilitres", "kmh": "km/h", "kph": "km/h"}
_TEMP = {"c": "C", "celsius": "C", "centigrade": "C", "f": "F", "fahrenheit": "F", "degrees": None}


def _calc(node):
    if isinstance(node, ast.Expression):
        return _calc(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        a, b = _calc(node.left), _calc(node.right)
        if isinstance(node.op, ast.Pow) and (abs(b) > 100 or abs(a) > 1e6):
            raise ValueError("too big")
        return _OPS[type(node.op)](a, b)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_calc(node.operand))
    raise ValueError("not a sum")


def _num(x):
    if isinstance(x, float) and (math.isinf(x) or math.isnan(x)):
        raise ValueError("bad number")
    if abs(x - round(x)) < 1e-9 and abs(x) < 1e15:
        return "{:,}".format(int(round(x))).replace(",", "")
    return ("{:.4f}".format(x) if abs(x) < 1 else "{:.2f}".format(x)).rstrip("0").rstrip(".")


def _unit(word):
    w = word.lower().rstrip(".")
    if w in _UNITS:
        return w
    if w.endswith("es") and w[:-2] in _UNITS:
        return w[:-2]
    if w.endswith("s") and w[:-1] in _UNITS:
        return w[:-1]
    return None


def _plural(key, n):
    name = _NAMES.get(key, key)
    if key in _NAMES:
        return name
    return name if n == 1 or name.endswith("s") else name + ("es" if name.endswith("inch") else "s")


def convert(t):
    m = re.match(r"^(?:convert )?(-?\d+(?:\.\d+)?) ?(?:degrees? )?([a-z/]+)(?: [a-z]+)? (?:to|in|into) "
                 r"(?:degrees? )?([a-z/]+)\??$", t)
    if not m:
        return None
    n, a, b = float(m.group(1)), m.group(2), m.group(3)
    ta, tb = _TEMP.get(a), _TEMP.get(b)
    if ta and tb and ta != tb:
        out = (n - 32) * 5 / 9 if ta == "F" else n * 9 / 5 + 32
        full = {"C": "Celsius", "F": "Fahrenheit"}
        return "{} {} is {} {}, sir.".format(_num(n), full[ta], "{:.1f}".format(out).rstrip("0").rstrip("."),
                                             full[tb])
    ua, ub = _unit(a), _unit(b)
    if not (ua and ub) or _UNITS[ua][0] != _UNITS[ub][0] or ua == ub:
        return None
    out = n * _UNITS[ua][1] / _UNITS[ub][1]
    return "{} {} is {} {}, sir.".format(_num(n), _plural(ua, n), _num(out), _plural(ub, out))


def answer(text):
    """The spoken answer, or None when it isn't a plain sum or conversion."""
    t = (text or "").strip().lower().rstrip("?.! ")
    t = _LEAD.sub("", t).strip()
    if not t or len(t) > 80:
        return None
    conv = convert(t)
    if conv:
        return conv
    m = re.match(r"^(?:the )?square root of (\d+(?:\.\d+)?)$", t)
    if m:
        return "The square root of {} is {}, sir.".format(_num(float(m.group(1))), _num(math.sqrt(float(m.group(1)))))
    m = re.match(r"^(\d+(?:\.\d+)?) ?(?:percent|%) of (\d+(?:\.\d+)?)$", t)
    if m:
        a, b = float(m.group(1)), float(m.group(2))
        return "{} percent of {} is {}, sir.".format(_num(a), _num(b), _num(a * b / 100))
    if not re.search(r"\d", t) or not re.search(r"\d\s*(?:[-+*/^x×÷]|plus|minus|times|divided|multiplied|over|"
                                                 r"squared|cubed|to the power|take away)", t):
        return None
    expr = t
    for pat, rep in _WORDS:
        expr = re.sub(pat, rep, expr)
    expr = expr.replace("^", "**").replace(",", "")
    if not re.match(r"^[\d\s.+\-*/()%]+$", expr):
        return None
    try:
        val = _calc(ast.parse(expr, mode="eval"))
    except (SyntaxError, ValueError, ZeroDivisionError, OverflowError, TypeError):
        return None
    said = (text or "").strip().rstrip("?.! ")
    said = _LEAD.sub("", said).strip()
    return "{} is {}, sir.".format(said[0].upper() + said[1:] if said else said, _num(val))
