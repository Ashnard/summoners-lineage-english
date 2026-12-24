"""Dump the original text for translators into the ignored work folder.

python -X utf8 tools/dump.py [--rom rom.gba] [--size 9000]
Writes work/jp/<group>_NN.txt, one "number|text" line per distinct string,
and work/jp/<group>_NN.ids with the matching addresses. tools/pack.py turns
finished "number|English" files into script/*.tsv.
"""
import argparse
import os

import engine
import rom as R
from build import canonical


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rom", default=os.path.join(engine.ROOT, "rom.gba"))
    ap.add_argument("--size", type=int, default=9000, help="characters per file")
    args = ap.parse_args()
    out = os.path.join(engine.ROOT, "work", "jp")
    os.makedirs(out, exist_ok=True)
    entries = R.strings(R.load(args.rom))
    ids, groups = canonical(entries), {}
    for e in entries:
        if ids[e.addr] == "%06X" % e.addr:
            groups.setdefault(e.group, []).append(e)
    for group, items in groups.items():
        files, size = [[]], 0
        for e in items:
            if size > args.size:
                files.append([])
                size = 0
            files[-1].append(e)
            size += len(e.jp)
        for n, part in enumerate(files, 1):
            base = os.path.join(out, f"{group}_{n:02}")
            with open(base + ".txt", "w", encoding="utf-8") as f:
                f.writelines(f"{i}|" + e.jp.replace("\n", "/") + "\n" for i, e in enumerate(part, 1))
            with open(base + ".ids", "w", encoding="utf-8") as f:
                f.writelines("%06X\n" % e.addr for e in part)
        print(group, len(items), "strings", len(files), "files", sum(len(e.jp) for e in items), "chars")


if __name__ == "__main__":
    main()
