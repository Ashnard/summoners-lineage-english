"""Font tables and code patches for the variable-width text engine."""
import os

import thumb
from charset import FONT, GLYPHS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OLD_FONT = 0x89E00
DIGIT_WIDTH = 6          # digits and the full-width space keep columns aligned
BLITTER, BLITTER_END = 0x49A0, 0x4DA4
GLYPHBUF = 0x03002A18    # scratch buffer of the blitter this replaces


def load_font():
    """{character: (advance, [12 row words])} from font/latin.txt"""
    glyphs, cur = {}, None
    with open(os.path.join(ROOT, "font", "latin.txt"), encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if line.startswith("char "):
                _, name, adv = line.split(" ")
                cur = " " if name == "space" else name
                glyphs[cur] = (int(adv), [])
            elif line and cur and not line.startswith("# "):
                glyphs[cur][1].append(sum(1 << 15 - x for x, c in enumerate(line) if c == "#"))
    return {c: (adv, ([0, 0] + rows + [0] * 12)[:12]) for c, (adv, rows) in glyphs.items()}


LATIN = load_font()


def _fullwidth(c):
    return chr(ord(c) + 0xFEE0) if c.isascii() and c.isalnum() else None


# English character -> glyph code. Letters and digits reuse the codes the game
# itself writes (numbers, player-entered names); punctuation gets new ones.
CODE = {}
for _c in LATIN:
    _f = _fullwidth(_c)
    CODE[_c] = FONT.index(_f) if _f else None
for _i, _c in enumerate(c for c in LATIN if CODE[c] is None):
    CODE[_c] = GLYPHS + _i
CODES = max(CODE.values()) + 1


def tables(rom):
    """(font bytes, width bytes, 8-pixel expansion table)"""
    font = bytearray(rom[OLD_FONT:OLD_FONT + GLYPHS * 24]) + bytearray((CODES - GLYPHS) * 24)
    widths = bytearray([12] * CODES)
    widths[1] = DIGIT_WIDTH
    for c, (adv, rows) in LATIN.items():
        code = CODE[c]
        font[code * 24:code * 24 + 24] = b"".join(r.to_bytes(2, "little") for r in rows)
        widths[code] = DIGIT_WIDTH if c.isdigit() else adv
    expand = b"".join(
        sum(1 << 4 * i for i in range(8) if n & 0x80 >> i).to_bytes(4, "little") for n in range(256))
    return bytes(font), small_font(font), bytes(widths), expand


def small_font(font):
    """The same letters for 8-pixel rows. Capitals fill rows 2-9 of the cell, so those rows are
    enough for most letters; letters with a tail give up two rows of their body instead."""
    tails = {CODE[c] for c in "gjpqyQ,;_"}
    out = bytearray()
    for code in range(len(font) // 24):
        rows = (2, 3, 4, 5, 6, 9, 10, 11) if code in tails else range(2, 10)
        for row in rows:
            out += font[code * 24 + row * 2:code * 24 + row * 2 + 2]
        out += bytes(8)
    return bytes(out)


def advance(widths, code):
    return widths[code] if code < CODES else 0


SHIMS = """
draw_tile:                      @ 0x63E0 (surface, tile, string, colour)
    push {r4,lr}
    sub sp, #8
    str r3, [sp]
    mov r3, r2
    mov r4, #255
    b by_tile
draw_count_tile:                @ 0x6330 (surface, tile, count, string, [colour])
    push {r4,lr}
    sub sp, #8
    ldr r4, [sp, #16]
    str r4, [sp]
    mov r4, r2
by_tile:
    lsr r2, r1, #5
    lsl r2, r2, #3
    lsl r1, r1, #27
    lsr r1, r1, #24
    b draw
draw_count:                     @ 0x638C (surface, x, y, count, [string], [colour])
    push {r4,lr}
    sub sp, #8
    ldr r4, [sp, #20]
    str r4, [sp]
    mov r4, r3
    ldr r3, [sp, #16]
    b draw
draw_xy:                        @ 0x644C (surface, x, y, string, [colour])
    push {r4,lr}
    sub sp, #8
    ldr r4, [sp, #16]
    str r4, [sp]
    mov r4, #255
draw:                           @ a name field holding a macro ignores the count
    str r4, [sp, #4]
    cmp r4, #1
    beq draw_go
    ldrh r4, [r3]
    lsr r4, r4, #12
    cmp r4, #14
    bne draw_go
    lsl r4, r4, #4
    str r4, [sp, #4]
draw_go:
    bl TEXT_CORE
    add sp, #8
    pop {r4}
    pop {r0}
    bx r0
"""


def install(put, u16, font, small, widths, expand, macros):
    """Write the engine. put(offset, bytes, expected) checks what it replaces."""
    syms = {"FONT": font, "SMALL": small, "WIDTHS": widths, "EXPAND": expand, "MACROS": macros,
            "CODES": CODES, "GLYPHBUF": GLYPHBUF, "SPACE": CODE[" "]}
    source = open(os.path.join(ROOT, "asm", "text.s"), encoding="utf-8").read()
    code, lab = thumb.assemble(source, 0x08000000 + BLITTER, syms)
    if BLITTER + len(code) > BLITTER_END:
        raise SystemExit(f"text engine is {len(code)} bytes, room for {BLITTER_END - BLITTER}")
    put(BLITTER, code, "f0b557464e46")

    # The four string-drawing entry points, over the body of 0x63E0.
    shim, sl = thumb.assemble(SHIMS, 0x080063E0, {"TEXT_CORE": lab["text_core"]})
    if len(shim) > 0x644C - 0x63E0:
        raise SystemExit(f"shims are {len(shim)} bytes")
    put(0x63E0, shim, "f0b55746")
    for entry, name in ((0x6330, "draw_count_tile"), (0x638C, "draw_count"), (0x644C, "draw_xy")):
        put(entry, thumb.assemble(f"b {name}", 0x08000000 + entry, sl)[0], "f0b5")

    # Strings in the 8x8 font (summon list, unit names on the map) use the small letters.
    text8, _ = thumb.assemble("""
        push {r4,lr}
        sub sp, #8
        lsr r1, r1, #3
        lsl r1, r1, #3
        lsr r2, r2, #3
        lsl r2, r2, #3
        ldr r4, =0x10F
        str r4, [sp]
        mov r4, #255
        str r4, [sp, #4]
        bl TEXT_CORE
        add sp, #8
        pop {r4}
        pop {r0}
        bx r0
        .pool
    """, 0x08005FF8, {"TEXT_CORE": lab["text_core"]})
    if len(text8) > 0x6028 - 0x5FF8:
        raise SystemExit(f"8x8 text is {len(text8)} bytes")
    put(0x5FF8, text8, "f0b5071c0d1c")

    def call(at, name, expected, pad=0):
        put(at, thumb.bl(0x08000000 + at, lab[name]) + b"\xc0\x46" * pad, expected)

    def ops(at, text, expected):
        put(at, thumb.assemble(text, 0x08000000 + at)[0], expected)

    # Message formatter: %s arguments and plain codes expand macros.
    for at in (0xA09A, 0xA0E8, 0xA120, 0xA172):
        call(at, "xstrcat", "f8f7")
    for at in (0xA0A0, 0xA0EE, 0xA126, 0xA178):
        call(at, "xstrlen", "f8f7")
    call(0xA150, "emit", "1048")
    ops(0xA154, "bne 0x0800A1A4", "24d1")
    put(0xA050, (0x05000200).to_bytes(4, "little"), "00010005")

    # Typewriter: advance by the glyph's width, one character every 2 frames.
    call(0xA6CE, "type_advance", "208c0c30", 1)
    call(0xA7BE, "type_advance", "208c0c30", 1)
    ops(0xA6A4, "mov r1, #2", "0321")

    # Layout computed as 12 * length.
    for at in (0x19748, 0x1B768):           # after the hero's name
        call(at, "width", None)
        ops(at + 4, "mov r1, r0\nnop\nnop", "410009188900")
    for at in (0x2241A, 0x23562, 0x236AC):  # centred on the screen
        call(at, "width", None)
        ops(at + 4, "mov r2, #240\nsub r1, r2, r0\nlsr r1, r1, #1\nnop\nnop", "1422121a510089184900")
    for at in (0x45FAA, 0x46004, 0x46048, 0x46092, 0x460DC, 0x46124):  # centred names
        call(at, "width", None)
        for o in range(at + 4, at + 10, 2):
            if u16(o) in (0x210C, 0x220C):
                put(o, bytes([1]), "0c")
                break
        else:
            raise SystemExit(f"no multiplier after {at:#x}")
    for at in (0x3A362, 0x5490C, 0x5DA38):  # right-aligned category names
        call(at, "width", None)
        ops(at + 4, "mov r2, r0\nnop\nnop\nnop", "013842001218")
        for o in range(at + 10, at + 20, 2):
            if u16(o) == 0x21DC:
                put(o, bytes([0xE8]), "dc")
                break
        else:
            raise SystemExit(f"no right edge after {at:#x}")

    # Word wrap for item descriptions (replaces "break every N characters").
    ops(0x21F4, "push {r4,lr}\nbl WRAP\npop {r4}\npop {r0}\nbx r0".replace("WRAP", str(lab["wrap"])), "30b5031c")

    # Sprite text: each 12-pixel object shows a slice of the rendered string.
    call(0x5256, "cells", "fdf7")
    ops(0x5302, "mov r1, r7\nnop\nnop", "19880225")
    ops(0x53CC, f"bl {lab['slice']}\nnop\nnop\nnop\nnop\nnop", "0904090c48004018")
    return len(code)
