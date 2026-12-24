"""Turn finished drafts (work/en/<file>.txt) into script/<file>.tsv.

A draft has one "number|English" line per line of work/jp/<file>.txt, with
{keyword} for the red text colour, [item] for the orange one, @ for the hero's
name and * for a page break. Checks numbering, colours and names.
"""
import glob
import os
import re
import sys

import engine
import layout

MARK = {"{": "<8B>", "}": "<8F>", "[": "<8C>", "]": "<8F>", "@": "<90>", "*": "<P>", "/": "\n"}


def expand(text, script):
    if not script:
        return text.replace("/", "\n").replace("~", "/")
    out = re.sub(r"[{}\[\]@*]", lambda m: MARK[m[0]], text)
    return out.replace("~", "\n")


def names(text):
    return sorted(set(re.findall(r"<(?:9.|A\d)>", text)))


def main():
    bad = 0
    for path in sorted(glob.glob(os.path.join(engine.ROOT, "work", "en", "*.txt"))):
        name = os.path.basename(path)[:-4]
        if len(sys.argv) > 1 and not any(name.startswith(a) for a in sys.argv[1:]):
            continue
        base = os.path.join(engine.ROOT, "work", "jp", name)
        jp = [l.rstrip("\n").split("|", 1)[1] for l in open(base + ".txt", encoding="utf-8")]
        ids = open(base + ".ids", encoding="utf-8").read().split()
        script, out = name.startswith("script"), {}
        for line in open(path, encoding="utf-8"):
            line = line.rstrip("\n")
            if not line:
                continue
            n, sep, text = line.partition("|")
            if not sep or not n.isdigit() or not 1 <= int(n) <= len(jp) or int(n) in out:
                print(f"{name}: bad line {line[:60]!r}")
                bad += 1
                continue
            n = int(n)
            en, src = expand(text, script), jp[n - 1]
            if script and src.endswith("<E>") and not en.endswith("<E>"):
                en += "<E>"
            if script:
                for what, a, b in (("missing names", [], [n for n in names(src) if n not in names(en)]),
                                   ("<E>", src.count("<E>"), en.count("<E>")),
                                   ("colours", True, "<8B>" in en or "<8C>" in en
                                    or not ("<8B>" in src or "<8C>" in src)),
                                   ("closing colours", en.count("<8B>") + en.count("<8C>"), en.count("<8F>"))):
                    if a != b:
                        print(f"{name}:{n}: {what} {a} / {b}: {src[:60]!r}")
                        bad += 1
            for c in re.sub(r"<[0-9A-FPE]{1,2}>|\n", "", en):
                if c not in engine.CODE and c not in "é–　○×":
                    print(f"{name}:{n}: no glyph for {c!r}")
                    bad += 1
            out[n] = en
        missing = [n for n in range(1, len(jp) + 1) if n not in out]
        if missing:
            print(f"{name}: {len(missing)} missing: {missing[:15]}")
        os.makedirs(os.path.join(engine.ROOT, "script"), exist_ok=True)
        with open(os.path.join(engine.ROOT, "script", name + ".tsv"), "w", encoding="utf-8", newline="\n") as f:
            f.writelines(f"{ids[n - 1]}\t{out[n]}\n".replace("\n", "\\n")[:-2] + "\n" for n in sorted(out))
        print(name, len(out), "of", len(jp))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
