# How this was made

This patch was made almost entirely by an AI. A person asked for it, set the rules (no assistant files in the
repository, be open about AI use, write down the process, follow a plan) and supplied the game file. Everything else
was done by Claude, Anthropic's AI model, working in Claude Code: the reverse engineering, the tools, the translation,
the redrawn pictures, the emulator tests and these documents.

**Nobody who reads Japanese has checked the translation.** Please read it with that in mind.

## The steps

The plan is in [plan.md](plan.md). This is what each part involved.

### 1. Reading the ROM

The font was found first, as 12x12 pictures of characters. Matching each picture to its character gave the text
encoding. From there the story text, the name tables and the menus could be read, along with the pointers and the
drawing code that uses them.

### 2. An English text engine

Fixed 12-pixel letters leave room for about 18 letters on a line, too few for English. The letter-drawing code was
rewritten so that each letter has its own width, which gives about 45. The letters were drawn for this project; no
existing font was copied. Test builds showed each line's address on screen, which proved that the text was connected
to the right places before anything was translated.

### 3. Translating

The story was translated scene by scene in order, straight from the Japanese, with one list of names and terms.
Names known from official English *Tales of Phantasia* releases use a familiar spelling (Cress, Mint, Klarth, Arche,
Chester, Suzu, Dhaos). Names that only appear in this game are our own readings.

Names of items, skills, classes and creatures were translated as sets so that related things match. Repetitive text,
such as "Halves damage taken from X attacks", was generated from patterns, each written by hand once.

A checker compared every line with its original: same line count, no lost names, colours or special codes, no
character missing from the font.

### 4. Pictures

Every compressed picture in the ROM was unpacked and looked at to find Japanese, and later the uncompressed ones too.
Those pictures are redrawn by a script when you build the patch, so the only game art in the repository is in the
README's screenshots.

### 5. Testing

The game was run in an emulator by scripts that press buttons and take screenshots, and the AI looked at the
screenshots. What that covered, and what it did not, is listed in the [README](../README.md#status).

To see later chapters without playing up to them, test copies of the game were made that start on a later map. A test
script also filled the inventory to check the item lists. Neither is part of the patch.

A separate scan looked for Japanese text the game could still reach. It found 16 short lines that the first
extraction had missed, such as Yes/No choices and save prompts. They are translated now.

Later, a test script ran the scenes of all 48 story, arena and EX stage maps one after another: openings, events, town
visits and endings, with each condition forced both ways. The Japanese game ran the same scenes, and both versions
carried out the same script commands in the same order. This showed 3,949 of the 4,022 text boxes, and the AI looked
through screenshots of them. It is not the same as playing: no battles were fought, and the scenes did not follow from
one another as they do in the real game.

After the first beta, three more checks were run: a new scan for leftover Japanese, a comparison of every text's width
with its box, and a count of the menu text that test runs had put on screen. Every item, relic, ring and skill
description was opened, and nearly every creature in the guide. About 1,850 of the 3,000 menu texts were seen. The
rest, such as most creature descriptions and many battle skill names, were only checked for language and width. What
these checks found is listed below.

### 6. A second pass

The AI then read the whole English text again next to the Japanese. No line needed retranslating for its meaning. The
changes were small: one spelling style throughout, a time-travel spell that did not quite read backwards in English,
a few stiff or wrong words, and class names in the class-change hints that did not match the class list. This was
still the AI checking its own work, not a review by a person. It also turned up the false pointer described below.

## What went wrong on the way

- The first dialogue crashed the game. The project's own assembler padded one-instruction patches to four bytes and so
  overwrote the next instruction. The padding was removed.
- The first extraction started inside some strings and produced fragments. It now skips any address that is in the
  middle of another string.
- The Japanese left on two nameplates was only noticed in screenshots. That led to the scan described above.
- The first survey of pictures only looked at compressed ones. Test screenshots then showed Japanese Yes/No buttons, which
  led to a table of uncompressed pictures: result banners, the unit menu and a target prompt. A second survey covered
  every uncompressed picture stored with its size.
- Unit lists showed garbage, because they use a second, smaller font with its own drawing code. They now use the new
  letters, and some class and terrain names were shortened to fit.
- Four bytes of script commands happened to look like a pointer to a line of text, in two places. The build "moved"
  that line and so overwrote the commands in two scenes, both where you find a ring. In the emulator the first one
  froze. The entry is gone, the scene now runs as it does in the Japanese game, and a check of every pointer found no
  other case.
- When you receive an item, its icon covered the word "Got". The Japanese line starts with a gap for the icon, and the
  translation had dropped it. The scene test showed this, and the gap is back in all six messages of that kind.
- The first beta could freeze when you traded items. The trade screens copy a description into a small buffer before
  drawing it, and the longer English ran past its end. A test that shows every description through the game's own
  routines stopped after 4 of 185. The copy now holds a short code instead of the text, and all 185 pass.
- Skill names overlapped on the unit's skill page, because the two columns are narrower than the names. The short
  names used there were cut down to fit. Some terrain names were too wide for the battle screen and are shorter too.
- One class-change hint, for Ninja, was still in Japanese. It is nearly all kanji, so the scan for Japanese text had
  taken it for data.
- Just before the second beta, a look inside a save file showed that it stores unit names as the patch's own codes,
  and the new build had renumbered them. A Goblin in an older save would have been called "Changes a unit's Bind
  resistance." The codes for those names are now fixed.

## Doing it again

See "Building from source" in the [README](../README.md#building-from-source). To work on the text, edit the files in
`script/`. Each line is an address, a tab and the English. `python tools/dump.py` writes the Japanese to
`work/`, which git ignores. `python tools/release.py VERSION` builds everything again and packs the release zip.
