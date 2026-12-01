---
type: code
area: skills
path: skills/calculator.py
summary: "An exact calculator with units, so sums aren't left to a language model's guesswork: 'what's 3.2 kN times 45 mm', 'convert 350 kelvin to Fahrenheit', "
aliases: [calculator.py]
tags: [code, skills]
updated: 2026-12-01
---
# skills/calculator.py

An exact calculator with units, so sums aren't left to a language model's guesswork: "what's 3.2 kN times 45 mm", "convert 350 kelvin to Fahrenheit", "2.5 kW for 3 hours in kWh", "sqrt(2) * sin(30 deg)", "1 atm in psi".

## Docstring (more)
Numbers, + - * / ^, brackets, functions (sqrt, sin, cos, tan, asin, acos,
atan, ln, log, log10, exp, abs, round), constants (pi, e, g, c, R, k_B,
N_A, h, sigma) and SI units with prefixes. "X to Y" / "X in Y" converts.
Nothing is ever run as code: the expression is parsed and walked by hand.

## Public names
- `Q` (class)
- `lookup`
- `evaluate`
- `unit_name`
- `fmt`
- `calculate`

## Tests
`tests/test_calculator.py`

## Lines
262

Part of [[Skills]]
