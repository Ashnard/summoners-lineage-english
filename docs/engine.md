# Engine notes

Addresses are file offsets in the original ROM (code `A9PJ`, 8 MiB, SHA-1
`c7bda17313fdef597ccec98502e71c7e61281c9b`). Add `0x08000000` for the address the game sees.
The build grows the ROM to 16 MiB; everything new goes from `0x800000` up.

## Text

Text is a list of 16-bit codes ending in 0. A code below `0x5CD` is a glyph number in the 12x12 font at
`0x89E00` (24 bytes each). The order of the glyphs is in [`tools/charset.py`](../tools/charset.py).

| Code | Meaning |
|---|---|
| `FF70` | new line |
| `FF72`, `FF71` | next page, end of message |
| `FF8B`-`FF8E`, `FF8F` | coloured text, back to normal |
| `FF90` | the hero's name, as the player typed it |
| `FF91`-`FFA3` | names of story characters |
| `FF00`-`FF04` | values the message formatter fills in |
| `Exxx` | new in this patch: insert text number `xxx` |

Where the text is ([`tools/rom.py`](../tools/rom.py)):

- **Story**: `0x2B1500`-`0x319000`, reached by unaligned pointers inside event scripts. The byte before the pointer
  is the script command.
- **Records**: items, classes, skills, units and so on keep names in fixed fields inside each record.
- **Tables**: menus, descriptions and guide entries, reached by ordinary pointers.

Story lines are moved to the new half of the ROM and their pointers changed. Names in records cannot move, because
there is no pointer. If the English does not fit the field, the field holds one `Exxx` code instead and the text is
stored elsewhere.

A save file keeps each unit's name as it was in its field, so it can hold an `Exxx` code. The codes of unit, class and
character names are therefore fixed in [`tools/saved_codes.tsv`](../tools/saved_codes.tsv), and the build gives other
texts the codes in between.

The trade screens copy an item or material description into a buffer of 84 bytes before drawing it. English does not
fit there, so the copy keeps the `Exxx` code instead of the text. Those descriptions have two codes in a row: the
plain text, then the same text with line breaks for the 120-pixel box. The copy routine (`wrap` in `asm/text.s`) adds
1 to pick the second. The build stops if a description needs more than 4 lines there.

## Variable-width font

The game draws every character 12 pixels wide. [`asm/text.s`](../asm/text.s) replaces the glyph routine at `0x49A0`
with one that uses a width for each character. [`tools/engine.py`](../tools/engine.py) installs it and changes the
places that worked out a length as 12 x characters: centred names, right-aligned labels, and the typewriter effect.
Lists and the map status bar have only 8 pixels of height and used a second font at `0x89620`; the routine at `0x5FF8`
now draws them with a shortened version of the same letters. Names that the game draws as sprites are cut from the same font in 12-pixel slices.

[`tools/thumb.py`](../tools/thumb.py) is a small Thumb assembler, so the build needs no toolchain. Each patch checks
the bytes it replaces and stops the build if they are not the expected ones.

The story window is 218 pixels by 3 lines. The build wraps story text to that size and adds pages when needed.

## Pictures

[`tools/graphics.py`](../tools/graphics.py) redraws text that is stored as pictures. It reads each picture from your
ROM, paints over the Japanese using the picture's own background, and draws the English with the letters in `font/`.

| Picture | Where |
|---|---|
| Menu panels, headers, logo | table at `0x1DDD10`: palette, tiles, size, map |
| Mode names | `0x1536D8`-`0x153708` |
| "Captured!" banner | `0x153714` |
| 29 chapter title cards | pointers at `0x9E6FC`-`0x9E8BC` |
| 15 race icons | `0x1ABB38`, 12 bytes apart |
| 13 pop-up windows, Yes/No buttons, results | table at `0x1D5A6C`, not packed: palette, size, tiles, width and height |

Packed pictures use the GBA's LZ77 format. The packer never copies from a distance of 1, because the console
unpacks into video memory two bytes at a time.

## Name entry

The keyboard is three pages of 65 codes at `0x8884C`. Page 1 is now letters and digits, page 2 is symbols, and page 3
is no longer reached. The two keys that added Japanese voicing marks are ordinary keys now. A name holds 6 characters.
