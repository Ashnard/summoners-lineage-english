"""A tiny Thumb-1 assembler: just enough for asm/text.s, no toolchain needed.

Supports labels, literal pools (`ldr rX, =value` + `.pool`), `bl`, the common
ALU / load / store forms, `.hword`, `.word` and `.align`.  Constants passed in
`syms` can be used anywhere a number can.
"""
import re

LO = {f"r{i}": i for i in range(8)}
REG = {**{f"r{i}": i for i in range(16)}, "sp": 13, "lr": 14, "pc": 15, "ip": 12}
ALU = {"and": 0, "eor": 1, "lsl": 2, "lsr": 3, "asr": 4, "neg": 9, "cmp": 10, "orr": 12, "mul": 13, "bic": 14}
COND = {"beq": 0, "bne": 1, "bhs": 2, "blo": 3, "bmi": 4, "bpl": 5, "bhi": 8, "bls": 9,
        "bge": 10, "blt": 11, "bgt": 12, "ble": 13}
MEM = {"str": (0x5000, 0x6000, 4), "strh": (0x5200, 0x8000, 2), "strb": (0x5400, 0x7000, 1),
       "ldr": (0x5800, 0x6800, 4), "ldrh": (0x5A00, 0x8800, 2), "ldrb": (0x5C00, 0x7800, 1),
       "ldrsh": (0x5E00, None, 2), "ldrsb": (0x5600, None, 1)}


class AsmError(Exception):
    pass


def _regs(text):
    mask = 0
    for part in text.strip("{} ").split(","):
        a, _, b = part.strip().partition("-")
        for r in range(REG[a], REG[b or a] + 1):
            mask |= 1 << r
    return mask


def bl(at, target):
    off = target - (at + 4)
    if not -0x400000 <= off < 0x400000:
        raise AsmError(f"bl out of range: {at:#x} -> {target:#x}")
    return bytes([off >> 12 & 0xFF, 0xF0 | off >> 20 & 7, off >> 1 & 0xFF, 0xF8 | off >> 9 & 7])


def assemble(source, org, syms=()):
    """Return (bytes, labels). Two passes: sizes first, then encodings."""
    syms = dict(syms)
    lines = []
    for n, raw in enumerate(source.splitlines(), 1):
        text = raw.split("@")[0].strip()
        m = re.match(r"(\w+):\s*(.*)", text)
        if m:
            lines.append((n, "label", m[1]))
            text = m[2]
        if text:
            op, _, rest = text.partition(" ")
            lines.append((n, op, rest.strip()))
    labels = {}
    for final in (False, True):
        out, pool = bytearray(), []

        def val(t):
            t = t.strip().lstrip("#")
            if t in labels:
                return labels[t]
            if t in syms:
                return syms[t]
            if not final and re.fullmatch(r"[A-Za-z_]\w*", t):
                return org
            return int(t, 0)

        def flush():
            if not pool:
                return
            while len(out) % 4:
                out.extend(b"\0\0")
            for at, reg, expr in pool:
                off = len(out) - ((at + 4) & ~3)
                if off > 1020:
                    raise AsmError("literal pool too far")
                out[at:at + 2] = (0x4800 | reg << 8 | off // 4).to_bytes(2, "little")
                out.extend((val(expr) & 0xFFFFFFFF).to_bytes(4, "little"))
            pool.clear()

        for n, op, rest in lines:
            try:
                at = len(out)
                if op == "label":
                    labels[rest] = org + at
                    continue
                if op == ".pool":
                    flush()
                    continue
                if op == ".align":
                    while len(out) % 4:
                        out.extend(b"\0\0")
                    continue
                if op == ".word":
                    out.extend((val(rest) & 0xFFFFFFFF).to_bytes(4, "little"))
                    continue
                if op == ".hword":
                    out.extend(val(rest).to_bytes(2, "little"))
                    continue
                if op == "bl":
                    out.extend(bl(org + at, val(rest)) if final else b"\0" * 4)
                    continue
                code = _encode(op, rest, org + at, val, final, pool, at)
                out.extend(code.to_bytes(2, "little"))
            except (KeyError, ValueError, AsmError) as e:
                raise AsmError(f"line {n}: {op} {rest}: {e!r}") from e
        flush()
    return bytes(out), labels


def _need(ok, what="operand out of range"):
    if not ok:
        raise AsmError(what)


def _encode(op, rest, addr, val, final, pool, at):
    if op == "nop":
        return 0x46C0
    if op in ("push", "pop"):
        mask = _regs(rest)
        extra = 0x100 if mask & (1 << (14 if op == "push" else 15)) else 0
        _need(not mask & ~(0xFF | 0xC000))
        return (0xB400 if op == "push" else 0xBC00) | extra | mask & 0xFF
    if op == "bx":
        return 0x4700 | REG[rest] << 3
    if op in COND or op == "b":
        off = val(rest) - (addr + 4)
        if op == "b":
            _need(not final or -2048 <= off < 2048, "branch too far")
            return 0xE000 | off >> 1 & 0x7FF
        _need(not final or -256 <= off < 256, "branch too far")
        return 0xD000 | COND[op] << 8 | off >> 1 & 0xFF
    if op in MEM:
        rd, _, tail = rest.partition(",")
        rd, tail = LO[rd.strip()], tail.strip()
        if tail.startswith("="):
            pool.append((at, rd, tail[1:]))
            return 0
        args = [a.strip() for a in tail.strip("[]").split(",")]
        by_reg, by_imm, size = MEM[op]
        if len(args) == 2 and args[1] in LO:
            return by_reg | LO[args[1]] << 6 | LO[args[0]] << 3 | rd
        off = val(args[1]) if len(args) == 2 else 0
        if args[0] == "sp":
            _need(op in ("ldr", "str") and off % 4 == 0 and off < 1024)
            return (0x9800 if op == "ldr" else 0x9000) | rd << 8 | off // 4
        _need(by_imm is not None and off % size == 0 and off // size < 32)
        return by_imm | off // size << 6 | LO[args[0]] << 3 | rd
    a = [x.strip() for x in rest.split(",")]
    imm = a[-1].startswith("#")
    if op in ("add", "sub") and a[0] == "sp":
        v = val(a[1])
        _need(v % 4 == 0 and v < 512)
        return 0xB000 | (0x80 if op == "sub" else 0) | v // 4
    if op in ("add", "sub") and len(a) == 3:
        base = (0x1C00 if imm else 0x1800) | (0x200 if op == "sub" else 0)
        v = val(a[2]) if imm else LO[a[2]]
        _need(0 <= v < 8)
        return base | v << 6 | LO[a[1]] << 3 | LO[a[0]]
    if op in ("mov", "cmp", "add", "sub") and imm:
        v = val(a[1])
        _need(0 <= v < 256)
        return {"mov": 0x2000, "cmp": 0x2800, "add": 0x3000, "sub": 0x3800}[op] | LO[a[0]] << 8 | v
    if op in ("lsl", "lsr", "asr") and imm:
        v = val(a[-1])
        _need(0 <= v < 32)
        src = a[1] if len(a) == 3 else a[0]
        return {"lsl": 0, "lsr": 0x800, "asr": 0x1000}[op] | v << 6 | LO[src] << 3 | LO[a[0]]
    if op == "add" and a[0] in LO and a[1] in LO:
        return 0x1800 | LO[a[1]] << 6 | LO[a[0]] << 3 | LO[a[0]]
    if op == "sub":
        return 0x1A00 | LO[a[1]] << 6 | LO[a[0]] << 3 | LO[a[0]]
    if op == "mov" and a[0] in LO and a[1] in LO:
        return 0x1C00 | LO[a[1]] << 3 | LO[a[0]]  # adds rd, rs, #0 (sets flags)
    if op in ("mov", "add") or op == "cmp" and not (a[0] in LO and a[1] in LO):
        d, s = REG[a[0]], REG[a[1]]
        return {"add": 0x4400, "cmp": 0x4500, "mov": 0x4600}[op] | (d & 8) << 4 | s << 3 | d & 7
    return 0x4000 | ALU[op] << 6 | LO[a[1]] << 3 | LO[a[0]]
