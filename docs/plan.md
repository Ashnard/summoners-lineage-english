# Project plan

Goal: a complete English patch for *Tales of the World: Summoner's Lineage* (GBA, Japan, 2003), released as a
patch only, with the tools and English text in this repository.

| # | Step | Finished when |
|---|------|---------------|
| 1 | Study the ROM: text codes, fonts, drawing code, pointers | Every known kind of text can be read out of the ROM |
| 2 | Extract the text | The extractor lists story, menus, tables and descriptions, each with a stable id |
| 3 | English engine: variable-width font, word spacing, moved text | A test build that shows every line's id runs in the emulator |
| 4 | Translate the story, in order, with one list of names and terms | All 3,475 lines are packed with no error from the checks |
| 5 | Translate tables, menus, skills, items and guide entries | Every string in the extractor's list has an English line |
| 6 | Redraw text that is stored as pictures | No Japanese picture found in the survey is left |
| 7 | Play-test in an emulator and fix what does not fit | The screens in the test route read correctly and saves work |
| 8 | Documents: README, how this was made, engine notes | They say plainly what was done by AI and what was checked |
| 9 | Package the patch | Applying it to a clean ROM gives exactly the tested build |

Rules kept throughout:

- No ROM data and no dumped Japanese script in the repository. The build needs your own copy of the game.
- Every engine change first checks that the bytes it replaces are the expected ones.
- Text lives in plain files under `script/`; nobody edits the ROM by hand.
