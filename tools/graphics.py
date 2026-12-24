"""Pictures that contain Japanese text, redrawn in English.

Nothing here holds game art: each picture is read from the original ROM, its
Japanese lettering is painted over with the picture's own background, and the
English is drawn with the letters in font/. The result is packed again and the
picture's pointer is moved.
"""
import os
import struct
from collections import Counter

from charset import FONT
from engine import CODE, LATIN, ROOT

BASE = 0x08000000
PANELS = 0x1DDD10        # {palette size, palette, tiles, width | height << 16, map} x 48
CARDS = range(0x9E6FC, 0x9E8CC, 4)
WHITE, INK = 15, 4       # panel lettering and its outline


# --- LZ77 as the GBA BIOS unpacks it ---------------------------------------

def unpack(rom, o):
    if rom[o] != 0x10:
        raise ValueError(f"no LZ77 data at {o:#x}")
    size, out, o = int.from_bytes(rom[o + 1:o + 4], "little"), bytearray(), o + 4
    while len(out) < size:
        flags, o = rom[o], o + 1
        for bit in range(8):
            if len(out) >= size:
                break
            if flags & 0x80 >> bit:
                v, o = rom[o] << 8 | rom[o + 1], o + 2
                for _ in range((v >> 12) + 3):
                    out.append(out[-(v & 0xFFF) - 1])
            else:
                out.append(rom[o])
                o += 1
    return bytes(out[:size])


def pack(data):
    """Distances of 1 are never used: the unpacker writes video RAM 16 bits at a time."""
    out, i, seen = bytearray(b"\x10" + len(data).to_bytes(3, "little")), 0, {}
    while i < len(data):
        at, flags = len(out), 0
        out.append(0)
        for bit in range(8):
            if i >= len(data):
                break
            best = (0, 0)
            for j in reversed(seen.get(data[i:i + 3], ())[-64:]):
                if i - j < 2:
                    continue
                if i - j > 0x1000:
                    break
                n = 3
                while n < 18 and i + n < len(data) and data[j + n] == data[i + n]:
                    n += 1
                best = max(best, (n, -(i - j)))
            n = best[0] or 1
            if n >= 3:
                flags |= 0x80 >> bit
                out += ((n - 3) << 12 | -best[1] - 1).to_bytes(2, "big")
            else:
                out.append(data[i])
            for k in range(i, i + n):
                seen.setdefault(data[k:k + 3], []).append(k)
            i += n
        out[at] = flags
    return bytes(out + bytes(-len(out) % 4))


# --- pictures as rows of colour numbers ------------------------------------

def cells(data):
    """4-bit tile data -> list of tiles, each 8 rows of 8 colour numbers"""
    return [[[data[t + y * 4 + x // 2] >> (x % 2 * 4) & 15 for x in range(8)] for y in range(8)]
            for t in range(0, len(data) - 31, 32)]


def tile_bytes(tile):
    return bytes(row[x] | row[x + 1] << 4 for row in tile for x in (0, 2, 4, 6))


def join(tiles, width):
    return [sum((t[y] for t in tiles[r:r + width]), []) for r in range(0, len(tiles), width) for y in range(8)]


def cut(img):
    return [[row[x:x + 8] for row in img[y:y + 8]] for y in range(0, len(img), 8) for x in range(0, len(img[0]), 8)]


def flip(tile, h, v):
    rows = tile[::-1] if v else tile
    return [r[::-1] for r in rows] if h else rows


class Panel:
    """A picture made of a tile set and a map."""

    def __init__(self, rom, index):
        self.at = PANELS + index * 20
        _, self.pal, self.tiles, size, self.map = struct.unpack_from("<5I", rom, self.at)
        self.width = size & 0xFFFF
        tiles = cells(unpack(rom, self.tiles - BASE))
        self.limit = len(tiles)
        entries = memoryview(unpack(rom, self.map - BASE)).cast("H")
        self.bank = [e >> 12 for e in entries]
        self.img = join([flip(tiles[e & 0x3FF], e & 0x400, e & 0x800) for e in entries], self.width)

    def save(self, put, append):
        tiles, index, entries = [], {}, []
        for tile, bank in zip(cut(self.img), self.bank):
            for f in range(4):
                key = tile_bytes(flip(tile, f & 1, f & 2))
                if key in index:
                    break
            else:
                f, key = 0, tile_bytes(tile)
                index[key] = len(tiles)
                tiles.append(key)
            entries.append(index[key] | f << 10 | bank << 12)
        if len(tiles) > self.limit + self.spare:
            raise SystemExit(f"picture {self.at:#x}: {len(tiles)} tiles, the original has {self.limit}")
        for off, old, data in ((8, self.tiles, b"".join(tiles)),
                               (16, self.map, struct.pack(f"<{len(entries)}H", *entries))):
            put(self.at + off, append(pack(data)).to_bytes(4, "little"), old.to_bytes(4, "little").hex())

    spare = 0


# --- lettering --------------------------------------------------------------

def line(text, big=False):
    """Pixel rows (lists of 0/1) of one line in the text font, or doubled with smoothed corners."""
    rows, square = [[] for _ in range(12)], set()
    for c in text:
        adv, bits = LATIN[c]
        if c in "BDEFLPR":       # these keep the corners of their stem when doubled
            square.add(len(rows[0]))
        for y in range(12):
            rows[y] += [bits[y] >> 15 - x & 1 for x in range(adv)]
    if not big:
        return rows
    rows = [[0] * len(rows[0])] + rows + [[0] * len(rows[0])]
    out = []
    for y in range(1, 13):
        up, mid, down = ([0] + r + [0] for r in rows[y - 1:y + 2])
        top, bottom = [], []
        for x in range(1, len(mid) - 1):
            b, d, e, f, h = up[x], mid[x - 1], mid[x], mid[x + 1], down[x]
            quad = [e] * 4
            if b != h and d != f and x - 1 not in square:
                quad = [d if d == b else e, f if b == f else e, d if d == h else e, f if h == f else e]
            top += quad[:2]
            bottom += quad[2:]
        out += [top, bottom]
    return out


def ink(rows):
    """(first, last) row and column that hold ink"""
    ys = [y for y, r in enumerate(rows) if any(r)]
    xs = [x for r in rows for x, v in enumerate(r) if v]
    return ys[0], ys[-1], min(xs), max(xs)


def draw(img, rows, x0, y0, fill, edge=None, shadow=None):
    """Draw pixel rows; fill may be a function of the row."""
    pts = [(x0 + x, y0 + y) for y, r in enumerate(rows) for x, v in enumerate(r) if v]

    def dot(x, y, c):
        if 0 <= y < len(img) and 0 <= x < len(img[0]):
            img[y][x] = c
    if shadow:
        for x, y in pts:
            for d in shadow[1]:
                dot(x + d[0], y + d[1], shadow[0])
    if edge is not None:
        for x, y in pts:
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    dot(x + dx, y + dy, edge)
    for x, y in pts:
        dot(x, y, fill(y - y0) if callable(fill) else fill)


def centred(rows, x0, x1, y0, y1):
    """Centre the ink across and the capital letters down (they fill rows 2-9 of 12)."""
    _, _, left, right = ink(rows)
    s = len(rows) // 12
    return (x0 + x1 - (right - left)) // 2 - left, (y0 + y1 - (8 * s - 1)) // 2 - 2 * s


# --- menu panels ------------------------------------------------------------

def wallpaper(rom, img):
    """The 16x16 pattern of the panels, taken from an empty one and lined up with this picture."""
    clean = Panel(rom, 28).img
    pattern = [row[32:48] for row in clean[32:48]]

    def score(shift):
        return sum(img[y][x] == pattern[(y + shift[1]) % 16][(x + shift[0]) % 16]
                   for y in range(len(img)) for x in range(len(img[0])))
    dx, dy = max(((dx, dy) for dx in range(0, 16, 8) for dy in range(0, 16, 8)), key=score)
    return [[pattern[(y + dy) % 16][(x + dx) % 16] for x in range(16)] for y in range(16)]


def erase(img, paper, x0, y0, x1, y1):
    """Clear an area to wallpaper, and mend border lines that the old outline ran into."""
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            img[y][x] = paper[y % 16][x % 16]
    for y in (y0 - 2, y0 - 1, y1 + 1, y1 + 2, y1 + 3):
        if not 0 <= y < len(img):
            continue
        row = [img[y][x] for x in range(x0, x1 + 1) if img[y][x] not in (2, 3, 4, WHITE)]
        common, n = Counter(row).most_common(1)[0] if row else (0, 0)
        for x in range(x0, x1 + 1):
            if img[y][x] in (2, 3, 4) or img[y][x] == WHITE and (len(img) == 16 or len(row) > (x1 - x0) / 2):
                img[y][x] = common if n > len(row) * 0.6 else paper[y % 16][x % 16]


# picture: [(area to clear, English, centre or left)]; areas are x0, y0, x1, y1 inclusive
LABELS = {
    6: [((8, 3, 73, 19), "Leader", "left")],
    7: [((22, 2, 88, 12), "Erase Data", "mid")],
    17: [((5, 2, 57, 12), "Defeat", "mid")],
    27: [((5, 2, 57, 12), "Victory", "mid")],
    29: [((16, 2, 94, 12), "Save Data", "mid")],
    20: [((10, 138, 37, 149), "Sym.", "mid"), ((42, 138, 69, 149), "ABC", "mid"),
         ((90, 138, 117, 149), "Next", "mid"), ((122, 138, 149, 149), "Back", "mid"),
         ((154, 138, 181, 149), "Erase", "mid"), ((202, 138, 229, 149), "Done", "mid")],
    26: [((10, 60, 45, 73), "Move", "right"), ((10, 76, 45, 89), "Attack", "right"),
         ((10, 92, 45, 105), "Defense", "right")],
    32: [((98, 6, 158, 16), "Circles", "mid"), ((162, 6, 190, 16), "Bases", "mid"),
         ((202, 6, 230, 16), "Units", "mid")],
    36: [((10, 62, 45, 69), "Equip", "mid")],
    37: [((8, 76, 47, 89), "Move", "right"), ((8, 92, 47, 105), "Attack", "right"),
         ((8, 108, 47, 121), "Defense", "right"), ((8, 124, 47, 137), "Equip", "right")],
    38: [((10, 62, 45, 69), "Skills", "mid")],
    39: [((10, 62, 45, 69), "Traits", "mid")],
    57: [((2, 2, 61, 13), "Victory", "mid")],
    45: [((13, 8, 44, 23), "Relics", "right"), ((13, 24, 44, 39), "Equip", "right"),
         ((13, 40, 44, 55), "Rings", "right")],
}
RESIST = ["Mag", "Phys", "Earth", "Water", "Fire", "Wind", "Thun", "Light", "Dark", "Para", "Psn", "Stone",
          "Bind", "Sleep", "Conf"]
RESULT = {0, 3, 31}      # battle result: one word down the middle column


def panels(rom, put, append):
    for i in sorted({*LABELS, *RESULT}):
        p = Panel(rom, i)
        paper = wallpaper(rom, p.img)
        labels = list(LABELS.get(i, ()))
        if i == 39:
            labels += [((4 + n % 3 * 48, 72 + n // 3 * 16, 28 + n % 3 * 48, 87 + n // 3 * 16), s, "left")
                       for n, s in enumerate(RESIST)]
        for (x0, y0, x1, y1), text, side in labels:
            erase(p.img, paper, x0, y0, x1, y1)
            rows = line(text)
            _, _, left, right = ink(rows)
            if right - left + 3 > x1 - x0 + 1:
                raise SystemExit(f"picture {i}: {text!r} is too wide")
            x, y = centred(rows, x0, x1, y0, y1)
            x = x if side == "mid" else x0 + 1 - left if side == "left" else x1 - 1 - right
            draw(p.img, rows, x, y, WHITE, INK)
        if i in RESULT:
            erase(p.img, paper, 109, 34, 130, 132)
            for x in range(109, 131):
                p.img[32][x], p.img[33][x] = paper[0][x % 16], paper[1][x % 16]
            for n, c in enumerate("RESULT"):
                rows = line(c, big=True)
                x, _ = centred(rows, 109, 130, 0, 20)
                draw(p.img, rows, x, 31 + n * 16, WHITE, INK)
        p.spare = 24
        p.save(put, append)
    return len(LABELS) + len(RESULT)


# --- framed headers ---------------------------------------------------------

def header(rom, put, append):
    """Mode names: 14x2 tiles without a map, plus the wide "mode select" title."""
    for at, text in ((0x1536D8, "Heroic Mode"), (0x1536E4, "Versus Mode"), (0x1536F0, "Guide"),
                     (0x1536FC, "Trade"), (0x153708, "Erase Data")):
        old = struct.unpack_from("<I", rom, at)[0]
        img = join(cells(unpack(rom, old - BASE)), 14)
        (plain, _), (fill, _) = Counter(sum((r[16:96] for r in img[4:12]), [])).most_common(2)
        for y in range(2, 15):
            img[y][9:104] = [plain] * 95
        rows = line(text)
        draw(img, rows, *centred(rows, 0, 111, 2, 13), fill)
        put(at, append(pack(b"".join(map(tile_bytes, cut(img))))).to_bytes(4, "little"),
            old.to_bytes(4, "little").hex())
    p = Panel(rom, 18)
    area = [r[34:126] for r in p.img[8:18]]
    plain, fill = (c for c, _ in Counter(sum(area, [])).most_common(2))
    for y in range(7, 19):
        for x in range(30, 130):
            if p.img[y][x] in {c for r in area for c in r}:
                p.img[y][x] = plain
    rows = line("Mode Select")
    draw(p.img, rows, *centred(rows, 0, 159, 7, 18), fill)
    p.spare = 4
    p.save(put, append)
    return 6


# --- chapter cards ----------------------------------------------------------

TITLES = """The Ancients' Legacy;Raid;The Dark Lord;The Twins;Wrath of the Forest;The Wandering Swordsman;The Trial
The City of Water in Peril;Land of Vengeance;To the Open Sea;Burning Feelings;Oasis of the Giants;The Summoner
The Lorekeeper;Demi-human Bandits;The Cleric;Village of the Elves;Revels of Darkness;Clan of Shadows
Corridors of Heaven;Lightning Strike;Stairway to Darkness;Dragon Assault;The Dark Lord Returns
March Through the Snow;Tower of Dreams;Cold Blood and Passion;That Which Is Sealed;The Final Battle"""
TITLES = TITLES.replace("\n", ";").split(";")


def rgb(rom, at, n=16):
    return [(v & 31, v >> 5 & 31, v >> 10 & 31) for v in struct.unpack_from(f"<{n}H", rom, at)]


def nearest(colour, palette, skip=()):
    return min((i for i in range(len(palette)) if i not in skip),
               key=lambda i: sum((a - b) ** 2 for a, b in zip(colour, palette[i])))


def cards(rom, put, append):
    """Title cards: the two dithered rows above the lettering repeat down to the lower border."""
    slots = [s for s in range(CARDS.start, CARDS.stop + 4, 4)
             if 0xA4C00 <= struct.unpack_from("<I", rom, s)[0] - BASE <= 0xB2118
             and rom[struct.unpack_from("<I", rom, s)[0] - BASE:][:4] == b"\x10\x00\x0f\x00"]
    if len(slots) != 30:
        raise SystemExit(f"{len(slots)} title cards, expected 30")
    for s, title in zip(slots, TITLES):
        at = struct.unpack_from("<I", rom, s)[0] - BASE
        pal = rgb(rom, at - 32)
        img = join(cells(unpack(rom, at)), 30)
        white = max(range(1, 16), key=lambda i: sum(pal[i]))
        dark = min(range(1, 16), key=lambda i: sum(pal[i]))
        for y in range(8, 26):
            img[y] = list(img[6 + y % 2])
        rows = line(title, big=True)
        width = ink(rows)[3] - ink(rows)[2]
        if width > 226:
            raise SystemExit(f"title card {title!r} is {width} pixels wide")
        x, y = centred(rows, 0, 239, 7, 23)
        draw(img, rows, x, y, white, shadow=(dark, ((1, 1), (1, 0), (2, 1), (2, 2), (1, 2))))
        old = rom[s:s + 4]
        put(s, append(pack(b"".join(map(tile_bytes, cut(img))))).to_bytes(4, "little"), old.hex())
    return len(TITLES)


# --- small sprites ----------------------------------------------------------

RACES = ["DH", "MC", "FM", "FF", "BS", "GI", "MM", "MF", "DR", "SP", "UD", "PR", "AD", "TH", "FA"]


def sprites(rom, put, append):
    for n, text in enumerate(RACES):
        at = 0x1ABB38 + n * 12
        old = struct.unpack_from("<I", rom, at)[0]
        img = join(cells(unpack(rom, old - BASE)), 2)
        for y in range(2, 14):
            img[y][2:14] = [1] * 12
        size, at_pal = struct.unpack_from("<2I", rom, at - 8)
        pal = rgb(rom, at_pal - BASE, size // 2)
        fill = max(range(2, len(pal)), key=lambda i: abs(sum(pal[i]) - sum(pal[1])))
        rows = line(text)
        x, y = centred(rows, 1, 13, 2, 13)
        draw(img, rows, x, y, fill)
        put(at, append(pack(b"".join(map(tile_bytes, cut(img))))).to_bytes(4, "little"),
            old.to_bytes(4, "little").hex())
    # Name entry: the lit-up versions of the two keyboard buttons, not compressed
    paper = wallpaper(rom, Panel(rom, 28).img)
    for at, text in ((0x163064, "ABC"), (0x163184, "ABC"), (0x1632A4, "Sym.")):
        img = join(cells(rom[at:at + 0x100]), 4)
        erase(img, paper, 2, 2, 28, 12)
        rows = line(text)
        draw(img, rows, *centred(rows, 0, 30, 2, 12), WHITE, INK)
        put(at, b"".join(map(tile_bytes, cut(img))), rom[at:at + 16].hex())
    return len(RACES) + 3


# --- "base captured" banner -------------------------------------------------

def captured(rom, put, append):
    at = 0x153714
    old = struct.unpack_from("<I", rom, at)[0]
    img = join(cells(unpack(rom, old - BASE)), 18)
    clear = img[0][0]
    # colours of the lettering by height, then of the glowing disc under it
    fill = [Counter(c for c in r if c >= 8 and c != clear).most_common(1) for r in img]
    fill = [f[0][0] if f else None for f in fill]
    disc = [Counter(r[2:9] + r[-9:-2] if y < 32 else r[45:100]).most_common(2) for y, r in enumerate(img)]
    disc = [next((c for c, _ in d if c != clear and c > 3), clear) for d in disc]
    for y in range(40):
        for x in range(144):
            inside = ((x - 71.5) / 72) ** 2 + ((y - 29) / 11) ** 2 <= 1
            img[y][x] = disc[y] if inside else clear
    font, x, rows = load_logo_font(), 0, [[] for _ in range(20)]
    for c in "CAPTURED!":
        for y in range(20):
            rows[y] += font[c][y] + [0] * 4
    x0 = (144 - len(rows[0]) + 4) // 2
    draw(img, rows, x0, 9, 1, edge=1)
    draw(img, rows, x0 + 1, 10, 1, edge=1)
    draw(img, rows, x0, 9, lambda y: fill[5 + y * 25 // 20] or fill[12])
    put(at, append(pack(b"".join(map(tile_bytes, cut(img))))).to_bytes(4, "little"), old.to_bytes(4, "little").hex())
    return 1


# --- pop-up windows and results ---------------------------------------------

WINDOWS = 0x1D5A6C       # {palette size, palette, tile bytes, tiles, width | height << 16} x 13, not compressed


def spaced(font, text, gap):
    rows = [[] for _ in range(20)]
    for c in text:
        for y in range(20):
            rows[y] += font[c][y] + [0] * gap
    return [r[:-gap] for r in rows]


def windows(rom, put, append):
    font = load_logo_font()

    def load(n):
        _, _, size, tiles, dim = struct.unpack_from("<5I", rom, WINDOWS + n * 20)
        return tiles - BASE, join(cells(rom[tiles - BASE:tiles - BASE + size]), (dim & 0xFFFF) // 8)

    def save(at, img):
        put(at, b"".join(map(tile_bytes, cut(img))), rom[at:at + 16].hex())

    clean = load(1)[1]
    pattern = [row[32:48] for row in clean[16:32]]

    def label(img, area, text, side="mid"):
        """Replace one label, with the background lined up to what is around it."""
        x0, y0, x1, y1 = area
        dx, dy = max(((dx, dy) for dx in range(16) for dy in range(16)), key=lambda s: sum(
            img[y][x] == pattern[(y + s[1]) % 16][(x + s[0]) % 16]
            for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)))
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                img[y][x] = pattern[(y + dy) % 16][(x + dx) % 16]
        rows = line(text)
        _, _, left, right = ink(rows)
        if right - left + 3 > x1 - x0 + 1:
            raise SystemExit(f"window label {text!r} is too wide")
        x, y = centred(rows, x0, x1, y0, y1)
        draw(img, rows, x if side == "mid" else x0 + 1 - left, y, WHITE, INK)

    for n, labels in {
        6: [((1, 1, 54, 14), "To Title")], 7: [((1, 1, 38, 14), "No")], 12: [((1, 1, 38, 14), "Yes")],
        8: [((9, 9, 168, 23), "Choose who to attack?", "left"), ((81, 33, 118, 46), "Yes"),
            ((145, 33, 182, 46), "No")],
        9: [((17, 9 + 16 * i, 78, 22 + 16 * i), s) for i, s in
            enumerate(("Rename", "Evolution", "Equip", "Fuse", "Evolve"))],
    }.items():
        at, img = load(n)
        for args in labels:
            label(img, *args)
        save(at, img)

    for n, text, ramp in ((2, "SUCCESS", (9, 10, 11, 12, 13)), (5, "FAILURE", (9, 10, 12, 13, 14))):
        at, img = load(n)
        wood = Counter(sum((r[16:120] for r in img[29:32]), [])).most_common(1)[0][0]
        for y in range(7, 32):
            for x in range(15, 128 if y < 29 else 120):
                img[y][x] = wood
        rows = spaced(font, text, 5)
        x0 = 71 - len(rows[0]) // 2
        draw(img, rows, x0, 9, lambda y: ramp[min(y // 4, 4)], shadow=(2, ((1, 1), (2, 1), (1, 2), (2, 2))))
        save(at, img)

    for n, text, ramp in ((10, "DEFEAT!", (9, 9, 10, 12, 14, 15, 14, 12, 10, 9)),
                          (11, "VICTORY!", (11, 11, 12, 13, 14, 15, 14, 13, 12, 11))):
        at, img = load(n)
        img = [[0] * len(r) for r in img]
        rows = spaced(font, text, 4)
        x0 = 52 - len(rows[0]) // 2
        ring = [(dx, dy) for dx in range(-3, 4) for dy in range(-3, 4) if dx * dx + dy * dy <= 10]
        draw(img, rows, x0, 10, 1, shadow=(1, ring))
        draw(img, rows, x0, 10, lambda y: ramp[y // 2], edge=3)
        save(at, img)
    return 9


# --- title logo -------------------------------------------------------------

def load_logo_font():
    glyphs, cur = {}, None
    with open(os.path.join(ROOT, "font", "logo.txt"), encoding="utf-8") as f:
        for row in f:
            row = row.rstrip("\n")
            if row.startswith("char "):
                cur = glyphs[row[5:]] = []
            elif row and cur is not None:
                cur.append([int(c == "#") for c in row])
    return glyphs


def logo(rom, put, append):
    p = Panel(rom, 43)
    pal = {9 + n: rgb(rom, p.pal - BASE + n * 32, 16 if n < 4 else 4) for n in range(4)}
    B = pal[11]
    bank = lambda x, y: p.bank[y // 8 * 30 + x // 8]
    col = lambda x, y: None if p.img[y][x] == 0 else pal[bank(x, y)][p.img[y][x]]

    def setc(x, y, c):
        b = bank(x, y)
        p.img[y][x] = nearest(B[c], pal[b], (0,))
    white, maroon, navy, yellow, cream, orange, red = 1, 2, 3, 11, 12, 13, 15
    blues = {B[i] for i in (1, 3, 4, 5, 6, 7, 8, 9)}
    # ribbon: paint out the yellow letters and the tips of the big ones
    for y in range(20, 37):
        for x in range(70, 173):
            c = col(x, y)
            if c in (B[yellow], B[orange]) and y < 35:
                setc(x, y, red)
            elif c in blues:
                setc(x, y, red if y < 32 else maroon if y < 36 else cream)
    coin = lambda x, y: (x - 129.5) ** 2 + (y - 48.5) ** 2 <= 10.5 ** 2
    # plate: paint out the big letters; the coin, wings and frames stay
    for y in range(30, 66):
        for x in range(17, 236 if y < 46 else 222):
            if coin(x, y) or y >= 62 and x > 212:
                continue
            if col(x, y) in blues or bank(x, y) == 11 and p.img[y][x] == 14 or x in range(213, 222) and col(x, y):
                setc(x, y, cream)
    text = line("TALES OF THE WORLD")
    _, _, left, right = ink(text)
    x0 = 121 - (right - left) // 2
    for x in range(left, right + 1):
        dy = round(3 * ((x0 + x - 121) / 52) ** 2)
        for y in range(12):
            if text[y][x]:
                setc(x0 + x + 1, 22 + y + dy + 1, maroon)
    for x in range(left, right + 1):
        dy = round(3 * ((x0 + x - 121) / 52) ** 2)
        for y in range(12):
            if text[y][x]:
                setc(x0 + x, 22 + y + dy, yellow)
    font = load_logo_font()
    pts = []
    for word, x, gap in (("SUMMONER'S", 18, 1), ("LINEAGE", 141, 3)):
        for c in word:
            pts += [(x + i, 39 + j, j) for j, r in enumerate(font[c]) for i, v in enumerate(r) if v]
            x += len(font[c][0]) + gap
    for reach, c in ((3, cream), (1, navy)):
        for x, y, _ in pts:
            for dx in range(-reach, reach + 1):
                for dy in range(-reach, reach + 1 + (c == navy)):
                    X, Y = x + dx, y + dy
                    if c == cream and (dx * dx + dy * dy > 10 or p.img[Y][X]):
                        continue
                    if not coin(X, Y):
                        setc(X, Y, c)
    shade = [4, 4, 5, 5, 5, 6, 6, 6, 6, 8, 5, 6, 6, 7, 7, 8, 8, 9, 1, 1]
    for x, y, j in pts:
        setc(x, y, shade[j])
    # trim the plate where only the old, taller letters needed it
    solid = {(x, y) for y in range(20, 70) for x in range(200, 240) if col(x, y) not in (None, B[cream])}
    for y in range(20, 64):
        for x in range(208, 240):
            if col(x, y) == B[cream] and not any((x + dx, y + dy) in solid for dx in range(-3, 4) for dy in range(-3, 4)
                                                 if dx * dx + dy * dy <= 10):
                p.img[y][x] = 0
    p.save(put, append)
    # the character designer's name in the copyright notice
    p = Panel(rom, 44)
    for y in range(12, 23):
        p.img[y][30:81] = [1] * 51
    draw(p.img, line("Kosuke Fujishima"), 31, 12, 2)
    p.spare = 8
    p.save(put, append)
    return 2


# --- name entry -------------------------------------------------------------

KEYS = 0x8884C           # three pages of 65 codes: two blocks of 5x5 keys, one of 3x5
SYMBOLS = (".,!?:" ";'\"-+" "/=~_&" "()[]*" "%<>×…", "12345" "67890" + " " * 15, "★♪＠" + " " * 12)


def keyboard(rom, put, append):
    """Page 1 becomes A-Z a-z 0-9, page 2 symbols; page 3 (the old Latin page) is no longer reached."""
    latin = rom[KEYS + 260:KEYS + 390]
    put(KEYS, latin, rom[KEYS:KEYS + 8].hex())
    code = lambda c: FONT.index("　") if c == " " else CODE.get(c) or FONT.index(c)
    put(KEYS + 130, struct.pack("<65H", *map(code, "".join(SYMBOLS))), rom[KEYS + 130:KEYS + 138].hex())
    first, second, third = (PANELS + i * 20 for i in (21, 22, 23))
    put(first + 4, rom[third + 4:third + 20], rom[first + 4:first + 20].hex())
    p = Panel(rom, 23)
    plain, colour = (c for c, _ in Counter(sum(p.img, [])).most_common(2))
    p.img = [[plain] * 224 for _ in range(80)]
    for block, x0, cols in zip(SYMBOLS, (0, 88, 176), (5, 5, 3)):
        for n, c in enumerate(block):
            cx, cy = x0 + n % cols * 16, n // cols * 16
            if c in LATIN and c != " ":
                rows = line(c)
                draw(p.img, rows, centred(rows, cx, cx + 15, 0, 15)[0], cy + 2, colour)
            elif c != " ":       # still drawn on the old katakana page
                old = Panel(rom, 22 if c in "★♪" else 23)
                sx, sy = {"★": (192, 64), "♪": (208, 64), "＠": (208, 0)}[c]
                for y in range(16):
                    p.img[cy + y][cx:cx + 16] = old.img[sy + y][sx:sx + 16]
    p.at = second
    kana = Panel(rom, 22)
    p.limit, p.tiles, p.map = kana.limit, kana.tiles, kana.map
    p.save(put, append)
    for at, old, new in ((0x52198, "0eda", "0ee0"), (0x521B0, "02da", "02e0"),     # no voicing-mark keys
                         (0x52B5C, "0220", "0020"), (0x52B60, "0120", "0020"),     # "ABC" button: page 1
                         (0x52AF2, "0220", "0120"), (0x52B2E, "0220", "0020")):    # L and R: pages 1 and 2 only
        put(at, bytes.fromhex(new), old)
    # default name, six characters
    put(0x87384, struct.pack("<6H", *(CODE[c] for c in "Fulein")),
        struct.pack("<6H", *(FONT.index(c) for c in "フレイン"), 0, 0).hex())
    return 2


def install(rom, put, append):
    return sum(f(rom, put, append) for f in (panels, header, cards, sprites, captured, windows, logo, keyboard))
