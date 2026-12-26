# Tales of the World: Summoner's Lineage - English translation (Game Boy Advance)

An unofficial English fan translation of *Tales of the World: Summoner's Lineage* (Namco, 2003), a strategy RPG that
never left Japan. The story, menus and text drawn as graphics are in English.

**Made with AI:** the translation, code and redrawn graphics are the work of Anthropic's Claude under human direction, and
nobody who reads Japanese has reviewed them. See [how this was made](docs/how-it-was-made.md).

**[Download](../../releases)** | [How to patch](#how-to-patch) | [Status](#status) | [How this was made](docs/how-it-was-made.md) | [Report a problem](../../issues)

| | | |
|:---:|:---:|:---:|
| ![Title screen](docs/screenshots/title.png) | ![Mode Select: Heroic Mode](docs/screenshots/mode-select.png) | ![Chapter card: The Ancients' Legacy](docs/screenshots/chapter.png) |
| ![Zex: You there! Where are you taking Professor Garrel!?](docs/screenshots/story.png) | ![Map with the Move, Status, Close menu](docs/screenshots/map.png) | ![Summon list with a Fighter's stats](docs/screenshots/summon.png) |
| ![Battle against four Harpies](docs/screenshots/battle.png) | ![Item list: Long Sword, Attack +5](docs/screenshots/items.png) | ![Fulein arrives in Arlee, the town of eternal night](docs/screenshots/arlee.png) |

## How to patch

You need your own copy of the Japanese game. No ROM is included here.

1. Download the zip from [Releases](../../releases) and unpack it.
2. Open [RomPatcher.js](https://www.marcrobledo.com/RomPatcher.js/) in your browser, or
   [Flips](https://github.com/Alcaro/Flips) on your computer.
3. Choose your Japanese ROM as the original file and `summoners-lineage-en.bps` as the patch.
4. Save the result as a new `.gba` file and open it in a Game Boy Advance emulator.

If the patcher rejects your ROM, compare it with these values:

| | Japanese original | Patched |
|---|---|---|
| Size | 8,388,608 bytes | 16,777,216 bytes |
| CRC32 | `9C534023` | `D499ED53` |
| SHA-1 | `c7bda17313fdef597ccec98502e71c7e61281c9b` | `60b45adad79c70d3b645f03bde7eb2e83a10892b` |

Start a new game: saves from the Japanese version have not been tested. To update, patch the original ROM again, not an
already patched one. In-game saves from an earlier beta are meant to keep working; emulator savestates are not.

## Status

**Beta (v1.0-beta2).** All the text and graphics we know of are translated, but nobody has played the whole
game in English yet.

| Part | Status |
|---|---|
| Story, menus, items, creature guide, graphics | Translated |
| Opening, start of the first map, a versus battle, saving, item lists, fusing | Tested |
| Scenes of all 48 story, arena and EX maps | Run by a test script; 98% of the text boxes seen |
| Item, relic, ring and skill descriptions | All seen on screen |
| Playing the maps from start to end | Not done |
| Evolving a unit, the "SUCCESS" and "DEFEAT!" banners | Not seen in the game yet |
| Two-system versus, trading, real hardware | Not tested (Mesen emulator only); the trade screens' descriptions were run through the game's own code |

Found a typo, cut-off text or a crash? Please [open an issue](../../issues) with a screenshot and the map or menu you were
in.

## Building from source

You need Python 3 with `numpy`, and your own Japanese ROM in this folder as `rom.gba`.

```sh
python tools/build.py    # writes the English ROM to build/
python tools/patch.py    # makes the patch and checks that it gives the same ROM
```

The English text is in `script/`. The [engine notes](docs/engine.md) explain how the game's text works.

## Credits

- **Original game:** Namco
- **Original character design:** Kōsuke Fujishima
- **English translation patch:** [Ashnard](https://github.com/Ashnard)

This is an unofficial fan project, not affiliated with or endorsed by Bandai Namco or the other rights holders. The game,
its characters and its artwork belong to their owners. Please do not share patched ROMs.

The tools and the English translation are under the [MIT License](LICENSE), which does not cover the game or its artwork,
including what appears in the screenshots.
