"""The native port as a Mac app, to play without decompdecomp (docs/PORTING.md, "GBA: checking the native port").

In it: the linked program, SDL, and the table of what the console's start-up code copies. Not the ROM: the player's own is
asked for, checked by its SHA-1 and read where it is, and the program is searched for the ROM's bytes before it is handed
over. The program does hold C made from the game's assembly instructions, so unlike the matched build's export this one is
for the person who made it, not to pass on."""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

from ..matched.export import rom_bytes_in
from .pipeline import BuildError, program

SCRIPT = r"""#!/bin/bash
# {name}: a native port, playing with your own ROM. No ROM is in this app.
here="$(cd "$(dirname "$0")" && pwd)"
support="$HOME/Library/Application Support/{ident}"
mkdir -p "$support"
check() {{ [ -f "$1" ] && [ "$(/usr/bin/shasum -a 1 < "$1" | cut -d' ' -f1)" = "{sha1}" ]; }}
rom="$(cat "$support/rom-path" 2>/dev/null)"
while ! check "$rom"; do
  [ -f "$rom" ] && osascript -e 'display alert "That is not the ROM this game needs" message "It needs the ROM whose SHA-1 is {sha1}."' >/dev/null
  rom="$(osascript -e 'POSIX path of (choose file with prompt "Choose your ROM of {name}")' 2>/dev/null)" || exit 0
done
printf '%s' "$rom" > "$support/rom-path"
exec "$here/game" "$rom" --save "$support/game.sav" > "$support/play.log" 2>&1
"""

README = """{name}
{underline}

The game as a program of this computer, built from your project's C. The ROM is not in here: you need your own dump, whose
SHA-1 is {sha1}. Open {name}.app: it asks for your ROM the first time. Its save is game.sav in
~/Library/Application Support/{ident}.

Keys: arrows, X (A), Z (B), A (L), S (R), Enter (Start), Backspace (Select). Gamepads work.

Keep this app to yourself: part of it is C made from the game's own instructions.
It runs on this kind of Mac ({machine}) only.
"""


def folder(root: Path) -> Path:
    return Path(root) / "build" / "gba-export" / "native"


def package(dest: Path, out: Path, *, title: str, sha1: str, image: bytes, sdl: Path, platform: str = sys.platform,
            machine: str = "") -> Path:
    """Pack the program linked in `out` into `dest` (replaced); returns the app. `sdl`: the folder holding libSDL3."""
    from ....port.wasm import export as shared  # (the Mac launcher and names, as the N64's)

    name, ident = shared._name(title), shared._ident(title) + "-native"
    built = program(out, True)
    if not built.is_file():
        raise BuildError("The game isn't linked for this Mac yet: run Compile for PC.")
    for file in (built, Path(out) / "start.bin"):
        if (at := rom_bytes_in(file, image)) is not None:
            raise BuildError(f"{file.name} holds bytes of the ROM (from offset 0x{at:X}): some C carries the game's data "
                             "itself. Nothing was exported.")
    if dest.exists():
        shutil.rmtree(dest)
    app = dest / f"{name}.app"
    macos, resources = app / "Contents" / "MacOS", app / "Contents" / "Resources"
    macos.mkdir(parents=True)
    resources.mkdir()
    # in Resources: the program reads start.bin beside itself, and only code may be in MacOS or the app can't be signed
    shutil.copy2(built, resources / "game")
    shutil.copy2(Path(out) / "start.bin", resources / "start.bin")
    shutil.copy2(Path(sdl) / "libSDL3.0.dylib", resources / "libSDL3.0.dylib")
    shutil.copy2(Path(out) / "mGBA-LICENSE.txt", resources / "mGBA-LICENSE.txt")
    fields = {"name": name, "ident": ident, "sha1": sha1}
    shared._write(resources / "play.sh", SCRIPT.format(**fields), executable=True)
    shared._write(app / "Contents" / "Info.plist", shared.PLIST.format(title=name, ident=ident, program="play"))
    shared._write(dest / "README.txt", README.format(underline="=" * len(name), machine=machine, **fields))
    if platform == sys.platform:
        shared._mac_stub(macos / "play")
        # the program looks for SDL where this computer keeps it: in the app it is beside the program
        moved = subprocess.run(["install_name_tool", "-add_rpath", "@executable_path", "-delete_rpath", str(sdl), str(resources / "game")],
                               capture_output=True, text=True, timeout=120)
        if moved.returncode:
            raise BuildError(f"pointing the program at its own SDL failed: {moved.stderr.strip()[-400:]}")
        shared._sign(app, [resources / "libSDL3.0.dylib", resources / "game"])
    else:  # packed elsewhere (tests)
        shutil.copy2(resources / "play.sh", macos / "play")
    return app
