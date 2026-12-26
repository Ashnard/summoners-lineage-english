"""ROM access, string decoding and the map of every string in the game.

strings(rom) returns one Entry per string:
  ptr    text reached through 32-bit pointers -> moved, pointers rewritten
  macro  text stored inside a record          -> replaced in place by one
         "macro" code that the patched text engine expands (docs/engine.md)
"""
import hashlib
import re
from collections import defaultdict, namedtuple

import numpy as np

from charset import FONT, GLYPHS

SHA1 = "c7bda17313fdef597ccec98502e71c7e61281c9b"
BASE = 0x08000000
Entry = namedtuple("Entry", "addr group kind jp end slots")


def load(path):
    rom = open(path, "rb").read()
    if hashlib.sha1(rom).hexdigest() != SHA1:
        raise SystemExit(f"{path}: not the expected Japanese ROM (sha1 {SHA1})")
    return rom


def u16(rom, o):
    return rom[o] | rom[o + 1] << 8


def u32(rom, o):
    return int.from_bytes(rom[o:o + 4], "little")


CTRL = {0xFF70: "\n", 0xFF72: "<P>", 0xFF71: "<E>"}


def decode(rom, o, limit=4000):
    """Decode a zero-terminated string; (None, o) if the bytes are not text."""
    out = []
    end = o + limit
    while o < end:
        c = u16(rom, o)
        o += 2
        if c == 0:
            return "".join(out), o
        if c < GLYPHS:
            out.append(FONT[c])
        elif c >= 0xFF00:
            out.append(CTRL.get(c) or "<%02X>" % (c & 0xFF))
        else:
            break
    return None, o


def _strip(s):
    return re.sub(r"<..?>|\n", "", s)


def _is_jp(s, ratio=0.25):
    t = _strip(s)
    return bool(t) and sum("ぁ" <= c <= "ヿ" or c in "。、・！？「」" for c in t) / len(t) > ratio


# Script opcodes followed by a text pointer.
TEXT_OPS = {0x22, 0x25, 0x26, 0x37, 0x38}
SCRIPT = (0x2B1500, 0x319000)
# Choices and nameplates that follow other opcodes, so the scan above misses them. 0x2B2326 looks like
# another one but isn't: the bytes 26 23 2B 08 at 0x2B7A4B and 0x301C36 are opcodes, not a pointer.
SCRIPT_EXTRA = (0x2B1CA2, 0x2B1CBA, 0x2B1CC0, 0x2B575A, 0x2CDFCC, 0x2D3EEC, 0x2D3F08, 0x2D3F0E)
CONDITIONS = (0x305C00, 0x316200)

# group, first record, stride, count, [(field offset, field name)]
RECORDS = [
    ("item", 0x93088, 0x58, 156, [(0, "name"), (0x18, "short")]),
    ("material", 0x1F74C8, 0x9C, 29, [(0, "name"), (0xE, "short"), (0x24, "desc"), (0x4A, "desc2"), (0x72, "use")]),
    ("chara", 0x201264, 0x14, 47, [(0, "name")]),
    ("ring", 0x22A2B8, 0x3C, 18, [(0, "name"), (0xE, "desc")]),
    ("class", 0x280A68, 0x70, 230, [(0, "name")]),
    ("skill", 0x286F3C, 0x34, 282, [(0, "name"), (0x16, "short")]),
    ("stage", 0x28A884, 0x50, 58, [(0, "name")]),
    ("terrain", 0x28BAA4, 0x1C, 44, [(0, "name")]),
    ("itemtype", 0x96628, 0x14, 21, [(0, "name"), (0xA, "short")]),
    ("race", 0x1ABBE4, 0x20, 15, [(0, "name")]),
    ("element", 0x1AACB4, 0x8, 9, [(0, "name")]),
    ("unit", 0x28BF74, 0x80, 37, [(0, "name")]),
]

# Pointer-reached menu text outside the scripts.
TABLES = [
    ("itemdesc", 0x967A0, 0x967D0), ("itemdesc", 0x9C85A, 0x9E300),
    ("system", 0x152BE0, 0x153460), ("stagetext", 0x1F9940, 0x200DF0),
]
# Strings that directly follow other data, not another string's 0.
TABLE_EXTRA = (0x9C85C, 0x152BEC, 0x152CB8, 0x152D26, 0x152F7A, 0x152FD8, 0x1531E4, 0x15330C)


def pointers(rom, lo=0x80000, hi=0x320000):
    a = np.frombuffer(rom, dtype=np.uint8).astype(np.uint32)
    v = a[:-3] | a[1:-2] << 8 | a[2:-1] << 16 | a[3:] << 24
    table = defaultdict(list)
    for i in np.nonzero((v >= BASE + lo) & (v < BASE + hi))[0]:
        table[int(v[i]) - BASE].append(int(i))
    return table


def strings(rom):
    ptr = pointers(rom)
    out = []
    # 1. scripts: opcode + unaligned pointer
    lo, hi = SCRIPT
    for addr in sorted(a for a in ptr if lo <= a < hi and a % 2 == 0):
        text, end = decode(rom, addr)
        if not text:
            continue
        slots = [s for s in ptr[addr] if (rom[s - 1] in TEXT_OPS or addr in SCRIPT_EXTRA) and lo <= s < hi]
        if slots and (_is_jp(text) or text.endswith("<E>") or len(text) > 2 or addr in SCRIPT_EXTRA):
            out.append(Entry(addr, "script", "ptr", text, end, slots))
    # 2. class-change conditions: text at +0x10 of an aligned record
    seen = {e.addr for e in out}
    lo, hi = CONDITIONS
    for addr in range(lo, hi, 16):
        text, end = decode(rom, addr)
        if u16(rom, addr - 2):  # still inside the previous string
            continue
        if text and addr not in seen and "\n" in text and (_is_jp(text) or "以上" in text):
            out.append(Entry(addr, "cond", "macro", text, end, []))
    # 3. records with inline name fields
    for group, start, stride, count, fields in RECORDS:
        for rec in range(start, start + count * stride, stride):
            for off, name in fields:
                text, end = decode(rom, rec + off)
                if text:
                    out.append(Entry(rec + off, f"{group}.{name}", "macro", text, end, []))
    # 4. aligned pointer tables
    for group, lo, hi in TABLES:
        for addr in sorted(a for a in ptr if lo <= a < hi and a % 2 == 0):
            text, end = decode(rom, addr)
            slots = [s for s in ptr[addr] if s % 4 == 0]
            if text and slots and (u16(rom, addr - 2) == 0 or addr in TABLE_EXTRA):
                out.append(Entry(addr, group, "ptr", text, end, slots))
    return out
