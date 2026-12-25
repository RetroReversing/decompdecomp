"""The words of a ROM that a run used as addresses: the export's second kind of proof (pointers.py reads the code, this
watches it run).

pointers.py follows values through each function, so it misses what a game only puts together while it runs: a table
of records reached through a pointer kept in a struct, a field read by a function that is handed the struct. The
reference emulator can follow the value itself (emulator/addresses.h): a word loaded from the ROM, carried through
registers, RAM and DMA, and then read through, jumped to or handed to the BIOS is an address, whatever the code around
it looks like. A number that is never used that way stays a number.

What runs have seen is kept in the project's build folder (addresses only, nothing of the game), and grows with every
run of other input: Check shiftability adds its own before it exports.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from . import emulator
from .split import BASE

FRAMES = 2000  # what an export watches when nothing asked for more: half a minute of the game


def file(root: Path) -> Path:
    return Path(root) / "build" / "addresses.json"


def _read(path: Path, image: bytes) -> dict:
    """What earlier runs of this same ROM, watched the same way, saw."""
    stamp = {"rom": hashlib.sha1(image).hexdigest(), "watched_by": emulator._stamp()}
    try:
        saved = json.loads(path.read_text(encoding="utf-8"))
        if all(saved.get(key) == value for key, value in stamp.items()):
            return saved
    except (OSError, ValueError, AttributeError):
        pass
    return {**stamp, "runs": [], "words": [], "copies": []}


def _address_in(image: bytes, at: int) -> bool:
    off = at - BASE
    if off < 0 or off & 3 or off > len(image) - 4:
        return False
    return BASE <= int.from_bytes(image[off:off + 4], "little") <= BASE + len(image)


def words(root: Path, rom: Path, image: bytes, *, inputs: str = "", frames: int = FRAMES, stop=lambda: False,
          log=print) -> tuple[set[int], list[tuple[int, int]]]:
    """(the addresses (of words) of `rom` that any run so far used as addresses, the (source, bytes) it copied out of
    the ROM in one go), running it with `inputs` for `frames` first unless that was done before. Empty, with a line
    saying why, where the emulator can't run."""
    path = file(root)
    saved = _read(path, image)
    seen = {int(word) for word in saved["words"]}
    copies = {(int(source), int(size)) for source, size in saved.get("copies", ())}
    key = f"{frames} {''.join(inputs.split()).upper()}"
    if key not in saved["runs"]:
        if emulator.ensure(log) is None:
            log("The reference emulator (mGBA) isn't installed, so only what the code itself shows is written as a "
                "name: install it under Compilers & tools to watch the game use the rest.")
        else:
            log(f"watching the game run for {frames} frames for the words it uses as addresses")
            try:
                run = emulator.run(rom, frames, inputs=inputs, addresses=True, stop=stop)
            except (emulator.EmulatorError, OSError) as error:
                if stop():
                    raise
                log(f"The game couldn't be watched ({str(error)[:200]}): only what the code shows is a name.")
            else:
                seen.update(use.origin for use in run.used)
                copies.update((copy.source, copy.bytes) for copy in run.copies)
                saved["copies"] = sorted(copies)
                if not run.timed_out:
                    saved["runs"].append(key)
                saved["words"] = sorted(seen)
                path.parent.mkdir(parents=True, exist_ok=True)
                tmp = path.with_suffix(".tmp")
                tmp.write_text(json.dumps(saved), encoding="utf-8")
                os.replace(tmp, path)
    return {word for word in seen if _address_in(image, word)}, sorted(copies)
