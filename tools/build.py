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
from layout import BOXES, LayoutError, fit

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

    placed, macros = {}, []

    def place(codes):
        key = tuple(codes)
        if key not in placed:
            placed[key] = append(b"".join(c.to_bytes(2, "little") for c in [*codes, 0]))
        return placed[key]

    macro_index = {}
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
        if len(codes) * 2 + 2 > e.end - e.addr:
            at = place(codes)
            if at not in macro_index:
                macro_index[at] = MACRO + len(macros)
                macros.append(at)
            codes = [macro_index[at]]
        put(e.addr, b"".join(c.to_bytes(2, "little") for c in [*codes, 0]))
    if len(macros) > 0x1000:
        raise SystemExit(f"{len(macros)} macros, the engine indexes 4096")

    font, small, widths, expand = engine.tables(orig)
    size = engine.install(put, lambda o: R.u16(orig, o), append(font), append(small), append(widths), append(expand),
                          append(b"".join(m.to_bytes(4, "little") for m in macros)))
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
