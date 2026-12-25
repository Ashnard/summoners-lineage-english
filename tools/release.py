"""Build everything again and pack the release zip: the patch, a short text file and the licence.

    python tools/release.py 1.0-beta

Stops if the README does not name this version or lists other checksums than the ROM just built.
"""
import argparse
import hashlib
import os
import subprocess
import sys
import zipfile
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAME = "summoners-lineage-en"
TEXT = """Tales of the World: Summoner's Lineage - English translation v{version}
Game Boy Advance, unofficial fan translation

HOW TO PATCH
1. You need your own copy of the Japanese game. No ROM is included.
2. Open a BPS patcher: https://www.marcrobledo.com/RomPatcher.js/ or Flips.
3. Choose your Japanese ROM as the original and {name}.bps as the patch.
4. Save the result as a new .gba file and open it in an emulator.

Start a new game: saves from the Japanese version have not been tested.

CHECKSUMS
Japanese original  CRC32 {src_crc}  SHA-1 {src_sha}
Patched            CRC32 {dst_crc}  SHA-1 {dst_sha}

KNOWN GAPS
Nobody has played the whole game in English yet. Two-system versus, trading
and real hardware are not tested.

MADE WITH AI
The translation, code and redrawn graphics were made by AI (Anthropic's Claude)
under human direction. Nobody who reads Japanese has reviewed them.

CREDITS
Original game: Namco. Original character design: Kosuke Fujishima.
English translation patch: Ashnard.
Not affiliated with or endorsed by Bandai Namco. Please do not share patched
ROMs. LICENSE.txt covers the patch's own code and text, not the game.
"""


def read(*path):
    with open(os.path.join(ROOT, *path), "rb") as f:
        return f.read()


def sums(data):
    return f"{zlib.crc32(data):08X}", hashlib.sha1(data).hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("version", help="for example 1.0-beta")
    version = ap.parse_args().version
    for tool in ("build.py", "patch.py"):
        subprocess.run([sys.executable, os.path.join(ROOT, "tools", tool)], check=True)
    src_crc, src_sha = sums(read("rom.gba"))
    dst_crc, dst_sha = sums(read("build", NAME + ".gba"))
    readme = read("README.md").decode("utf-8")
    for value in (f"v{version}", src_crc, src_sha, dst_crc, dst_sha):
        if value not in readme:
            raise SystemExit(f"README.md does not mention {value}")
    text = TEXT.format(version=version, name=NAME, src_crc=src_crc, src_sha=src_sha, dst_crc=dst_crc, dst_sha=dst_sha)
    files = {
        NAME + ".bps": read("build", NAME + ".bps"),
        "README.txt": text.replace("\n", "\r\n").encode("ascii"),
        "LICENSE.txt": read("LICENSE"),
    }
    out = os.path.join(ROOT, "build", f"{NAME}-v{version}.zip")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            z.writestr(zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0)), data, zipfile.ZIP_DEFLATED)
    print(f"{out}: {os.path.getsize(out)} bytes, SHA-1 {sums(open(out, 'rb').read())[1]}")


if __name__ == "__main__":
    main()
