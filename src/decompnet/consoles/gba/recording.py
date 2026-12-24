"""The buttons of a game played in gba-recomp's window, as a playthrough script. gba-recomp writes them itself when
RECOMP_RECORD_INPUT names a file: `gba-input v1`, then a `<frame> <hexmask>` line at each change, a button's bit clear
while it is held; the mask holds from that frame on. Its window takes no script, so a recording starts at boot, on a
blank save, and can't be replayed or extended there (docs/PORTING.md, "GBA: playthroughs")."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from .emulator import BUTTONS

ENV = "RECOMP_RECORD_INPUT"
HEADER = "gba-input v1"


def record_env(file: Path) -> dict[str, str]:
    return {ENV: str(file)}


def fresh_rom(rom: Path, folder: Path) -> Path:
    """The ROM as a recording's run names it: a link in a folder of its own, so the game starts with a blank save (as
    the runs that check the recording do) and the user's save is left alone."""
    link = Path(folder) / "record.gba"
    try:
        link.symlink_to(Path(rom).resolve())
    except OSError:
        try:
            os.link(rom, link)
        except OSError:
            shutil.copyfile(rom, link)
    return link


def read_recording(path: Path) -> dict:
    """What port/playthrough.py's parse_recording gives, from gba-recomp's file. A script's frames are the reference
    emulator's, one later than the player's."""
    from ...port import playthrough

    lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines() if Path(path).is_file() else []
    converted = []
    for line in lines[1:] if lines and lines[0].strip() == HEADER else []:
        frame, _, mask = line.strip().partition(" ")
        try:
            held = ~int(mask, 16)
            at = int(frame) + 1
        except ValueError:
            continue
        names = "+".join(name for bit, name in enumerate(BUTTONS) if held >> bit & 1)
        converted.append(f"{at}:{names or '-'}:1")
    normal = Path(path).with_suffix(".script")
    normal.write_text("\n".join(converted), encoding="utf-8")
    return playthrough.parse_recording(normal)
