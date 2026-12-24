# Tales of the World: Summoner's Lineage - English translation (Game Boy Advance)

An unofficial English fan translation of *Tales of the World: Summoner's Lineage* (Namco, 2003), a strategy RPG that
never left Japan. The story, menus, items, skills, creature guide and text drawn as graphics are in English, with a
new font whose letters each have their own width.

**[Download the patch](../../releases)** | [How to patch](#how-to-patch) | [Status](#status) | [Report a problem](../../issues)

| | | |
|:---:|:---:|:---:|
| ![Title screen](docs/screenshots/title.png) | ![Mode Select: Heroic Mode](docs/screenshots/mode-select.png) | ![Chapter card: The Ancients' Legacy](docs/screenshots/chapter.png) |
| ![Zex: You there! Where are you taking Professor Garrel!?](docs/screenshots/story.png) | ![Map with the Move, Status, Close menu](docs/screenshots/map.png) | ![Summon list with a Fighter's stats](docs/screenshots/summon.png) |
| ![Battle against four Harpies](docs/screenshots/battle.png) | ![Item list: Long Sword, Attack +5](docs/screenshots/items.png) | ![Fulein arrives in Arlee, the town of eternal night](docs/screenshots/arlee.png) |

## How to patch

You need your own copy of the Japanese game. No ROM is included here.

1. Download `summoners-lineage-en.bps` from [Releases](../../releases).
2. Open a BPS patcher: [RomPatcher.js](https://www.marcrobledo.com/RomPatcher.js/) runs in your browser, or use
   [Flips](https://github.com/Alcaro/Flips) on your computer.
3. Choose your Japanese ROM as the original file and the `.bps` file as the patch.
4. Apply it, save the result as a new `.gba` file and open that in a Game Boy Advance emulator.

If the patcher rejects your ROM, it is a different or modified copy. Compare it with these values:

| | Japanese original | Patched |
|---|---|---|
| Size | 8,388,608 bytes | 16,777,216 bytes |
| CRC32 | `9C534023` | `29EDF686` |
| SHA-1 | `c7bda17313fdef597ccec98502e71c7e61281c9b` | `e57819edd52c41486fc5b292ea2ff8635bd67089` |

Start a new game: saves from the Japanese version have not been tested. When you update, patch the original Japanese ROM
again, not an already patched one.

## Status

**Beta.** All the text and graphics we know of are translated, but nobody has played the whole game in English yet.

| Part | Status |
|---|---|
| Story, tutorial, town talk and arena | Translated; not checked by anyone who reads Japanese |
| Menus, items, skills, classes and creature guide | Translated |
| Logo, chapter cards, banners and other graphics | Redrawn in English |
| Name entry | English keyboard, up to 6 letters |
| Opening, start of the first map, a versus battle, saving and loading | Tested |
| Story, arena and EX stage scenes | All 48 maps run by a test script, showing 98% of the text boxes; no freezes caused by the translation |
| Playing the maps through from start to end | Not done |
| Item lists and fusing | Tested |
| Evolving a unit; the "SUCCESS" and "DEFEAT!" banners | Translated, not seen in the game yet |
| Two-system versus and trading | Not tested |
| Real hardware | Not tested (checked in the Mesen emulator only) |

Found a typo, cut-off text or a crash? Please [open an issue](../../issues) with a screenshot and say which map or menu
you were in.

## Building from source

You need Python 3 with `numpy`. Put your own Japanese ROM in this folder as `rom.gba`, then run:

```sh
python tools/build.py    # writes the English ROM to build/
python tools/patch.py    # makes the patch and checks that it gives the same ROM
```

The English text is in `script/`. See [how this was made](docs/how-it-was-made.md), the
[engine notes](docs/engine.md) and the [plan](docs/plan.md) for the rest.

## Credits

- **Original game:** Namco
- **Original character design:** Kōsuke Fujishima
- **English translation patch:** [Ashnard](https://github.com/Ashnard)

This is an unofficial fan project, not affiliated with or endorsed by Bandai Namco or the other rights holders. The game,
its characters and its artwork belong to their owners. Please do not share patched ROMs.

### License

The tools and the English translation are under the [MIT License](LICENSE). The game, its characters and its original
artwork, including what appears in the screenshots, are not covered by it.

### AI disclaimer

<sub>The translation, code and redrawn graphics in this patch were made by AI (Anthropic's Claude) under human direction,
and nobody who reads Japanese has reviewed them. Mistakes are likely, and corrections are welcome.
[How this was made](docs/how-it-was-made.md) has the details.</sub>
