"""Hardware values held in a console's reversing emulator: words it keeps in the game's memory for a whole run.

Some cartridges carry hardware of their own that no emulator has. Action Replay MAX (GBA) waits at its first screen
for a switch on its case, read from a register in the cartridge: without it no run gets past "the switch is OFF",
so nothing after it can be watched, traced or played through. Holding the word the register would read lets it on.

The values come from the project's own file (FILE, in its folder: addresses and numbers, no game data) once the user
saved some, an empty list included, else from what the console recognises in the cartridge (its emulator's
`automatic_values`). The emulators' `run` asks `for_run` itself, so every run has them, a tool or check added later
too: a run finds the file in the folders its ROM is in, which covers the images a check builds inside the project.
"""
from __future__ import annotations

import json
import os
import re
import shutil
from pathlib import Path

from .network import NetworkError

FILE = "hardware-values.json"
MOST = 64
NOTE = 200
DEPTH = 8  # folders above the ROM to look in: a check's shifted image is build/<check>/work/ inside the project
_NUMBER = re.compile(r"^(0x)?[0-9a-fA-F]{1,8}$")


def _word(value, what: str) -> int:
    text = str(value).strip()
    if not _NUMBER.match(text):
        raise NetworkError(f"{what}: `{text[:40]}` isn't a hex number of at most 8 digits, such as 0x6000.")
    return int(text, 16)


def parse(values, ranges) -> list[dict]:
    """The values in their saved form, sorted by address, or a NetworkError saying what to fix. `ranges`: the memory
    this emulator can hold, [(start, end, name)]."""
    if not isinstance(values, list) or len(values) > MOST:
        raise NetworkError(f"Give a list of at most {MOST} values.")
    out = {}
    for n, entry in enumerate(values, 1):
        if not isinstance(entry, dict):
            raise NetworkError(f"Value {n} needs an address and a value.")
        address, value = _word(entry.get("address", ""), f"Address {n}"), _word(entry.get("value", ""), f"Value {n}")
        if address % 4:
            raise NetworkError(f"Address {n}: 0x{address:08X} isn't a multiple of 4. A value is a whole 32-bit word: "
                               "give the word that holds the register.")
        if not any(start <= address < end for start, end, _ in ranges):
            raise NetworkError(f"Address {n}: 0x{address:08X} can't be held. The emulator holds "
                               + ", ".join(f"{name} (0x{start:08X} to 0x{end - 1:08X})" for start, end, name in ranges) + ".")
        if address in out:
            raise NetworkError(f"Address {n}: 0x{address:08X} is listed twice.")
        out[address] = {"address": f"0x{address:08X}", "value": f"0x{value:08X}",
                        "note": " ".join(str(entry.get("note") or "").split())[:NOTE]}
    return [out[a] for a in sorted(out)]


def saved(folder: Path, ranges) -> list[dict] | None:
    """The values the user saved in this project folder; None when they saved none (an empty list is a choice)."""
    path = Path(folder) / FILE
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as error:
        raise NetworkError(f"{path} can't be read ({error}): save the hardware values again (Porting tab).") from None
    return parse(data.get("values") if isinstance(data, dict) else None, ranges)


def save(folder: Path, values: list[dict]) -> None:
    path = Path(folder) / FILE
    tmp = path.with_name(f".{FILE}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps({"values": values}, indent=1) + "\n", encoding="utf-8")
    tmp.replace(path)


def forget(folder: Path) -> None:
    (Path(folder) / FILE).unlink(missing_ok=True)


def carry(old: Path, new: Path) -> None:
    """A reimport's new folder gets the old one's values (it replaces the folder, and may run the game on the way)."""
    if (Path(old) / FILE).is_file():
        shutil.copyfile(Path(old) / FILE, Path(new) / FILE)


def automatic(rom: Path, emulator) -> list[dict]:
    """What the console recognises in this cartridge; [] for most games."""
    recognise = getattr(emulator, "automatic_values", None)
    return parse(recognise(Path(rom)), emulator.HELD_RANGES) if recognise is not None and Path(rom).is_file() else []


def words(values: list[dict]) -> dict[int, int]:
    return {int(v["address"], 16): int(v["value"], 16) for v in values}


def for_run(rom: Path, emulator) -> dict[int, int]:
    """{address: word} to hold in a run of `rom` in `emulator` (a Console.emulator module); {} for an emulator
    that can hold none (it names no HELD_RANGES)."""
    if not getattr(emulator, "HELD_RANGES", ()):
        return {}
    for folder in Path(rom).resolve().parents[:DEPTH]:
        if (own := saved(folder, emulator.HELD_RANGES)) is not None:
            return words(own)
    return words(automatic(rom, emulator))
