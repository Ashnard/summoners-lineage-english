"""Make the BPS patch, then apply it to the original again and compare.

    python tools/patch.py [--rom rom.gba] [--built build/summoners-lineage-en.gba] [--out build/summoners-lineage-en.bps]

Data the build only moved is written as "copy from the original", so the patch carries no parts of the game.
"""
import argparse
import hashlib
import os
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE_READ, TARGET_READ, SOURCE_COPY, TARGET_COPY = range(4)
BLOCK = 16


def number(n):
    out = bytearray()
    while True:
        low, n = n & 0x7F, n >> 7
        if n == 0:
            out.append(low | 0x80)
            return bytes(out)
        out.append(low)
        n -= 1


def make(src, dst):
    index = {}
    for i in range(0, len(src) - BLOCK, 4):
        index.setdefault(src[i:i + BLOCK], i)
    out = bytearray(b"BPS1" + number(len(src)) + number(len(dst)) + number(0))
    pos = pending = src_at = dst_at = 0

    def command(kind, length):
        out.extend(number((length - 1) << 2 | kind))

    def offset(new, old):
        d = new - old
        out.extend(number(abs(d) << 1 | (d < 0)))

    def flush():
        nonlocal pending
        if pending:
            command(TARGET_READ, pending)
            out.extend(dst[pos - pending:pos])
            pending = 0

    def same(a, i, b, j):
        n = 0
        while i + n < len(a) and j + n < len(b) and a[i + n] == b[j + n]:
            n += 1
        return n

    while pos < len(dst):
        here = same(src, pos, dst, pos) if pos < len(src) and src[pos] == dst[pos] else 0
        if here >= (1 if not pending else 4) or here and pos + here == len(dst):
            flush()
            command(SOURCE_READ, here)
            pos += here
            continue
        if pos and dst[pos] == dst[pos - 1]:
            run = same(dst, pos - 1, dst, pos)
            if run >= 8:
                flush()
                command(TARGET_COPY, run)
                offset(pos - 1, dst_at)
                dst_at = pos - 1 + run
                pos += run
                continue
        at = index.get(dst[pos:pos + BLOCK])
        if at is not None:
            n = same(src, at, dst, pos)
            flush()
            command(SOURCE_COPY, n)
            offset(at, src_at)
            src_at = at + n
            pos += n
            continue
        pending += 1
        pos += 1
    flush()
    for data in (src, dst):
        out += zlib.crc32(data).to_bytes(4, "little")
    return bytes(out + zlib.crc32(out).to_bytes(4, "little"))


def apply(src, patch):
    at = 4

    def read():
        nonlocal at
        n, shift = 0, 1
        while True:
            b = patch[at]
            at += 1
            n += (b & 0x7F) * shift
            if b & 0x80:
                return n
            shift <<= 7
            n += shift
    size, target, meta = read(), read(), read()
    if patch[:4] != b"BPS1" or size != len(src) or zlib.crc32(src) != int.from_bytes(patch[-12:-8], "little"):
        raise SystemExit("the patch is not for this ROM")
    at += meta
    out, src_at, dst_at = bytearray(), 0, 0
    while at < len(patch) - 12:
        n = read()
        kind, n = n & 3, (n >> 2) + 1
        if kind == SOURCE_READ:
            out += src[len(out):len(out) + n]
        elif kind == TARGET_READ:
            out += patch[at:at + n]
            at += n
        else:
            d = read()
            d = -(d >> 1) if d & 1 else d >> 1
            if kind == SOURCE_COPY:
                src_at += d
                out += src[src_at:src_at + n]
                src_at += n
            else:
                dst_at += d
                for _ in range(n):
                    out.append(out[dst_at])
                    dst_at += 1
    if len(out) != target or zlib.crc32(out) != int.from_bytes(patch[-8:-4], "little"):
        raise SystemExit("the patched ROM is wrong")
    return bytes(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--rom", default=os.path.join(ROOT, "rom.gba"))
    ap.add_argument("--built", default=os.path.join(ROOT, "build", "summoners-lineage-en.gba"))
    ap.add_argument("--out", default=os.path.join(ROOT, "build", "summoners-lineage-en.bps"))
    args = ap.parse_args()
    src, dst = open(args.rom, "rb").read(), open(args.built, "rb").read()
    patch = make(src, dst)
    if apply(src, patch) != dst:
        raise SystemExit("applying the patch did not give the built ROM")
    with open(args.out, "wb") as f:
        f.write(patch)
    print(f"{args.out}: {len(patch)} bytes, applies cleanly")
    print(f"patched ROM SHA-1 {hashlib.sha1(dst).hexdigest()}")


if __name__ == "__main__":
    main()
