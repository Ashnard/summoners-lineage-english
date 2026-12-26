"""Line wrapping and box limits, in pixels of the variable-width font.

Limits were measured in the game with `build.py --marker`; see docs/engine.md.
"""
import re

import engine

# group: (pixels per line, lines per page)
BOXES = {"buffer": 1000, "script": (218, 3), "trade": (120, 4)}
TOKEN = re.compile(r"<[0-9A-FPE]{1,2}>|.", re.S)
# Longest value of the names the formatter inserts (<90> is the hero).
NAME_WIDTH = 48


class LayoutError(Exception):
    pass


def char_width(tok):
    if len(tok) > 1:
        return NAME_WIDTH if re.fullmatch(r"<(0[0-4]|9.|A.)>", tok) else 0
    if tok.isdigit():
        return engine.DIGIT_WIDTH
    glyph = engine.LATIN.get(tok)
    return glyph[0] if glyph else 12


def width(text):
    return sum(char_width(t) for t in TOKEN.findall(text))


def wrap(text, limit):
    """Greedy wrap of one paragraph at spaces."""
    lines, cur = [], ""
    for word in text.split(" "):
        trial = f"{cur} {word}" if cur else word
        if cur and width(trial) > limit:
            lines.append(cur)
            cur = word
        else:
            cur = trial
        if width(cur) > limit:
            raise LayoutError(f"word wider than {limit}px: {word!r}")
    return lines + [cur]


def trade(first, second, joined):
    """Item text for the narrow trade screens: ([first, second] with line breaks). The game puts the two
    parts on separate lines for items and runs them together (joined) for materials."""
    limit, rows = BOXES["trade"]
    text = "\n".join(wrap(first + second, limit)) if joined else None
    parts = [text[:len(first)], text[len(first):]] if joined else ["\n".join(wrap(t, limit)) for t in (first, second)]
    lines = "".join(parts).count("\n") + 1 + (not joined)
    if lines > rows:
        raise LayoutError(f"{lines} lines in the trade screen, room for {rows}: {first!r}")
    return parts


def fit(text, entry):
    """Lay the text out for its box: wrap, then split into pages."""
    if entry.group != "script" or entry.jp[-3:] != "<E>":
        return text
    limit, rows = BOXES["script"]
    body, end = (text[:-3], "<E>") if text.endswith("<E>") else (text, "")
    if not end:
        body, end = text, "<E>"
    pages = []
    for page in body.split("<P>"):
        lines = [l for part in page.strip("\n").split("\n") for l in wrap(part, limit)]
        for i in range(0, len(lines), rows):
            pages.append("\n".join(lines[i:i + rows]))
    return "<P>".join(pages) + end
