---
type: code
area: skills
path: skills/sight.py
summary: "Seeing the screen as text, for free: 'what's on my screen?', 'read me that error', 'what does this page say?', 'show me this page's code'"
aliases: [sight.py]
tags: [code, skills]
updated: 2026-12-16
---
# skills/sight.py

Seeing the screen as text, for free: "what's on my screen?", "read me that error", "what does this page say?", "show me this page's code".

## Docstring (more)
In order of preference, all on this PC and free:
1. The browser extension (browser_extension/) for web pages: the page's address,
   text and selection, and its HTML when he asks to check the code.
2. Windows UI Automation: the text an app shows (the same thing screen readers
   use), for Word, Explorer, Settings, VS Code, error dialogs...
3. Windows' built-in OCR for anything drawn as pixels (images, video, PDFs
   that are pictures). The screenshot stays on the PC.
The text goes to the normal (free) model. look_at_screen, which sends a
picture to Claude (paid), is only for understanding images.

## Public names
- `front_window`
- `window_text`
- `ocr_screen`
- `ocr_image`
- `ocr_words`
- `read`
- `recent`
- `is_screen_ref`
- `screen_text`
- `read_screen`

## Uses
`skills`

## Tests
`tests/test_sight.py`

## Lines
348

**Dec 16 (wave 4):** Windows OCR 'TypeError: Invalid parameter count' fix: the screenshot reaches OCR by whichever route this PC's pywinrt accepts (raw DataWriter bytes, then a CryptographicBuffer, then a PNG decoded by Windows); the working route is remembered. Needs winrt-Windows.Storage + winrt-Windows.Security.Cryptography too (`OCR_PACKAGES`).

Part of [[Skills]]
