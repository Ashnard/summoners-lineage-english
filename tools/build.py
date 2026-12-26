"""Build the English ROM: python -X utf8 tools/build.py [--rom rom.gba] [--marker]

Reads script/*.tsv (id <TAB> English), installs the text engine, writes the
text to the space added after 8 MB, and logs every write so that nothing
outside known text and code sites can change.
"""
import argparse
import glob
import os
import re

import engine
import graphics
import rom as R
from charset import FONT
from layout import BOXES, LayoutError, fit, trade

ROOT = engine.ROOT
SIZE = 0x1000000
MACRO = 0xE000
TAG = re.compile(r"<([0-9A-F]{2})>|<(P)>|<(E)>|(\n)")
QUOTES = str.maketrans({"–": "-", "é": "e"})


def encode(text):
    """English text with <8B>-style tags -> list of character codes."""
    out, i = [], 0
    text = text.translate(QUOTES)
    while i < len(text):
        m = TAG.match(text, i)
        if m:
            out.append(0xFF00 | int(m[1], 16) if m[1] else 0xFF72 if m[2] else 0xFF71 if m[3] else 0xFF70)
            i = m.end()
            continue
        c = text[i]
        code = engine.CODE.get(c)
        if code is None:
            code = FONT.find(c)
        if code < 0:
            raise ValueError(f"no glyph for {c!r} in {text!r}")
        out.append(code)
        i += 1
    return out


def load_script():
    table = {}
    for path in sorted(glob.glob(os.path.join(ROOT, "script", "*.tsv"))):
        with open(path, encoding="utf-8") as f:
            for n, line in enumerate(f, 1):
                line = line.rstrip("\n")
                if not line or line.startswith("#"):
                    continue
                key, tab, en = line.partition("\t")
                if not tab or not en:
                    raise SystemExit(f"{path}:{n}: expected id<TAB>text")
                if key in table:
                    raise SystemExit(f"{path}:{n}: duplicate id {key}")
                table[key] = en.replace("\\n", "\n")
    return table


def canonical(entries):
    """{entry: id}. Repeated Japanese lines in one group share the first id."""
    first, out = {}, {}
    for e in entries:
        out[e.addr] = first.setdefault((e.group, e.jp), "%06X" % e.addr)
    return out


def translate(entries, script, marker=False):
    """{address: English}; raises on lines that do not fit their box."""
    ids, out, errors, missing = canonical(entries), {}, [], []
    for e in entries:
        key = "%06X" % e.addr
        en = script.get(key) or script.get(ids[e.addr])
        if en is None:
            if marker:
                en = f"[{key}] The quick brown fox jumps over the lazy dog" if e.group == "script" else f"{key}"
                en += "<E>" if e.jp.endswith("<E>") else ""
            else:
                missing.append((key, e.group, e.jp))
                continue
        try:
            out[e.addr] = fit(en, e)
        except LayoutError as err:
            errors.append(f"{key} {e.group}: {err}")
    return out, errors, missing


def trade_texts(orig, texts):
    """{address: text with line breaks} for the descriptions that the trade screens show."""
    records = {name: (start, stride, count) for name, start, stride, count, _ in R.RECORDS}
    out, errors = {}, []

    def add(a, b, joined):
        try:
            parts = trade(texts.get(a, ""), texts.get(b, ""), joined)
        except LayoutError as err:
            errors.append(f"{a:06X}: {err}")
            return
        for addr, part in zip((a, b), parts):
            if addr in texts and out.setdefault(addr, part) != part:
                errors.append(f"{addr:06X}: needs two sets of line breaks")

    start, stride, count = records["item"]
    for rec in range(start, start + count * stride, stride):
        add(R.u32(orig, rec + 0x4C) - R.BASE, R.u32(orig, rec + 0x50) - R.BASE, False)
    start, stride, count = records["material"]
    for rec in range(start, start + count * stride, stride):
        add(rec + 0x24, rec + 0x4A, True)
    return out, errors


def saved_codes():
    """{address: macro code} for names that end up in save files."""
    with open(os.path.join(ROOT, "tools", "saved_codes.tsv"), encoding="utf-8") as f:
        rows = [line.split("\t") for line in f.read().splitlines() if not line.startswith("#")]
    return {int(addr, 16): int(code, 16) for code, addr in rows}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rom", default=os.path.join(ROOT, "rom.gba"))
    ap.add_argument("--out", default=os.path.join(ROOT, "build", "summoners-lineage-en.gba"))
    ap.add_argument("--marker", action="store_true", help="show the id of every untranslated line")
    args = ap.parse_args()
    orig = R.load(args.rom)
    new = bytearray(orig) + bytearray(b"\xff" * (SIZE - len(orig)))
    written = {}

    def put(off, data, expected=None):
        """Overwrite original bytes, checking them first; never write twice."""
        want = bytes.fromhex(expected) if expected else b""
        if orig[off:off + len(want)] != want:
            raise SystemExit(f"{off:#x}: expected {want.hex()}, found {orig[off:off + len(want)].hex()}")
        for i, b in enumerate(data):
            if written.setdefault(off + i, b) != b:
                raise SystemExit(f"{off + i:#x}: written twice")
        new[off:off + len(data)] = data

    top = len(orig)

    def append(data):
        nonlocal top
        at, top = top, (top + len(data) + 3) & ~3
        if top > SIZE:
            raise SystemExit("expanded ROM is full")
        new[at:at + len(data)] = data
        return R.BASE + at

    entries = R.strings(orig)
    texts, errors, missing = translate(entries, load_script(), args.marker)

    placed, macros = {}, {}

    def place(codes):
        key = tuple(codes)
        if key not in placed:
            placed[key] = append(b"".join(c.to_bytes(2, "little") for c in [*codes, 0]))
        return placed[key]

    broken, bad = trade_texts(orig, texts)
    errors += bad
    macro_index = {}
    saved = saved_codes()
    for addr, code in saved.items():
        at = place(encode(texts[addr]))
        if macros.setdefault(code, at) != at:
            raise SystemExit(f"{addr:06X}: code {code:04X} already stands for another name")
        macro_index.setdefault(at, code)
    free = MACRO

    def macro(at, parts):
        """The code for a text, taking the first free run of codes if it is new."""
        nonlocal free
        if at not in macro_index:
            while any(free + i in macros for i in range(len(parts))):
                free += 1
            macro_index[at] = free
            macros.update((free + i, part) for i, part in enumerate(parts))
        return macro_index[at]

    for e in entries:
        en = texts.get(e.addr)
        if en is None:
            continue
        codes = encode(en)
        if len(codes) > BOXES["buffer"]:
            errors.append(f"{e.addr:06X}: {len(codes)} characters, the message buffer holds {BOXES['buffer']}")
        # Script text and %-formats are read raw, so their pointers move.
        # Everything else is a label the draw code may copy: use a macro.
        if e.kind == "ptr" and (e.group == "script" or re.search(r"<(E|0\d)>", e.jp)):
            at = place(codes).to_bytes(4, "little")
            for slot in e.slots:
                put(slot, at, (R.BASE + e.addr).to_bytes(4, "little").hex())
            continue
        if e.addr in broken and (len(codes) * 2 + 2 > e.end - e.addr or broken[e.addr] != en):
            # Two macros in a row: the text, then the same text with line breaks (see wrap in asm/text.s).
            at = place(codes), place(encode(broken[e.addr]))
            codes = [macro(at, at)]
        elif len(codes) * 2 + 2 > e.end - e.addr:
            at = place(codes)
            codes = [saved.get(e.addr) or macro(at, (at,))]
        put(e.addr, b"".join(c.to_bytes(2, "little") for c in [*codes, 0]))
    count = max(macros) + 1 - MACRO
    if count > 0x1000:
        raise SystemExit(f"{count} macros, the engine indexes 4096")
    blank = place([])
    table = [macros.get(MACRO + i, blank) for i in range(count)]

    font, small, widths, expand = engine.tables(orig)
    size = engine.install(put, lambda o: R.u16(orig, o), append(font), append(small), append(widths), append(expand),
                          append(b"".join(m.to_bytes(4, "little") for m in table)))
    pictures = graphics.install(orig, put, append)

    if errors or (missing and not args.marker):
        print("\n".join(errors[:60]))
        for key, group, jp in missing[:20]:
            print("missing", key, group, repr(jp))
        raise SystemExit(f"{len(errors)} errors, {len(missing)} missing lines")
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "wb") as f:
        f.write(new)
    print(f"{args.out}: {len(texts)} strings, {len(macros)} macros, engine {size} bytes, "
          f"{pictures} pictures, {(top - len(orig)) // 1024} KB of 8192 KB used")


if __name__ == "__main__":
    main()
