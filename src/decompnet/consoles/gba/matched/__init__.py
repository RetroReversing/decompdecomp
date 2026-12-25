"""A GBA game played with the project's own matched C, and the ROM's own code for everything else (docs/PORTING.md, "GBA:
your matched C"). The GBA's `Console.matched_build` part, what the N64's compatibility build is for that console.

gba-recomp's released program plays it: it loads a library of functions by address and interprets the user's ROM where
the library has none. This one's functions are the project's C (pipeline.py: source.py, lower.py), run inside the machine by
runtime.c. The ROM is read when the game plays, and is in no file built here.

- `build` makes the library in the project's build/gba-matched folder and says which functions run from C, and why
  each of the others doesn't.
- `offer_library`, `play_command` and `environment` open the game in gba-recomp's window with it.
- rom_code.py puts gba-recomp's translation of the ROM under the C, in the user's own build only.
- headless.py runs it with no window, for checks: memory, pictures, sound and calls, with the C and without.
- export.py makes the Mac app and the folder that play it without decompdecomp, with options.py's choices.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
import time
from pathlib import Path

from .. import recomp
from ..recording import fresh_rom, read_recording, record_env  # noqa: F401  (its window is gba-recomp's too)
from . import abi, export, lower, options
from .pipeline import STEPS, TOOLS, BuildError, disagreements
from .pipeline import build as _build

NAME = "gba-recomp"
TOOL = "gba-recomp"
RUNTIME = "gba-matched"
MODE = "matched"
MODE_NAME = "Your matched C, the ROM for the rest"
MODE_SUMMARY = ("Compiles your matched functions for this computer and plays the game with them. The ROM's own code runs "
                "for every function without C, and for any you switch off.")
RUNTIME_SUMMARY = "Graphics, sound, saves and controllers in gba-recomp's window. No BIOS file needed."
# the same with the ROM's code translated instead of interpreted (rom_code.py). Play only: it is made from the ROM
TRANSLATED_RUNTIME = "gba-matched-translated"
TRANSLATED_NAME = "gba-recomp, the ROM translated"
TRANSLATED_SUMMARY = ("Faster: the ROM's code for functions without C is translated to compiled code instead of interpreted. "
                      "The first time takes a few minutes more. Play here only: the result holds code made from your ROM, "
                      "so it isn't exported.")
READY = "decompdecomp: "  # runtime.c's line when the library is loaded, before the count

__all__ = ["BuildError", "STEPS", "TOOLS", "abi", "build", "export", "folder", "library", "load", "lower", "options"]


def folder(root: Path) -> Path:
    return Path(root) / "build" / "gba-matched"


def library(out: Path, translated: bool = False) -> Path:
    """The last build's library; `translated`: the one with the ROM's translation under the C (never exported)."""
    return Path(out) / f"matched{'-translated' if translated else ''}.{ {'darwin': 'dylib', 'win32': 'dll'}.get(sys.platform, 'so')}"


def load(root: Path) -> dict | None:
    """The last build's summary for a project folder, or None."""
    try:
        return json.loads((folder(root) / "matched.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def build(functions: list[dict], total: int, address, thumb, image: bytes, out: Path, log=print, stop=lambda: False,
          step=lambda phase, done=None, total=None: None, *, target: Path | None = None, universal: bool = False,
          translated: Path | None = None, every: list[dict] = ()) -> dict:
    """Build the library from the matched functions (each {name, vram, size, thumb, code, c}, or {..., "why"} when its C is
    already known not to do) of a game with `total` functions; returns, and writes to matched.json, its summary. `target`:
    the library's file, else `library(out)`; `universal`: for both kinds of Mac (the export's)."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "matched.json").unlink(missing_ok=True)  # an interrupted build leaves no summary
    usable = [f for f in functions if "why" not in f]
    made = _build(usable, address, thumb, image, out, target or library(out, translated is not None), log=log, stop=stop, step=step,
                  universal=universal, translated=translated, every=every)
    why = {**{f["name"]: f["why"] for f in functions if "why" in f}, **made["why"]}
    (out / "calls.json").write_text(json.dumps(disagreements(usable, made["results"]), indent=1, sort_keys=True), encoding="utf-8")
    at = {f["name"]: f["vram"] for f in functions}
    summary = {"at": time.time(), "functions": total, "matched": len(functions), "translated": translated is not None,
               "built": [{"name": n, "vram": at[n]} for n in made["built"]],
               "refused": [{"name": n, "vram": at[n], "why": w} for n, w in sorted(why.items())]}
    pending = out / "matched.json.pending"
    pending.write_text(json.dumps(summary, indent=1), encoding="utf-8")
    pending.replace(out / "matched.json")
    return summary


def calls(out: Path) -> dict[int, int]:
    """{address: how often its C ran} in the last game played (each entry from the ROM's code and from other C)."""
    try:
        lines = (Path(out) / "counts.txt").read_text(encoding="utf-8").splitlines()
        out_counts: dict[int, int] = {}
        for key, count, _ in (line.split(" ", 2) for line in lines):
            address = int(key, 16) & ~1  # (overlays share one)
            out_counts[address] = out_counts.get(address, 0) + int(count)
        return out_counts
    except (OSError, ValueError):
        return {}


def interpreted(out: Path) -> dict[str, int] | None:
    """{function's name: how often the last game ran it as the ROM's own code}; None before a game has run."""
    try:
        lines = (Path(out) / "counts.txt.rom").read_text(encoding="utf-8").splitlines()
        return {name: int(count) for _, count, name in (line.split(" ", 2) for line in lines)}
    except (OSError, ValueError):
        return None


def environment(out: Path, original=()) -> dict[str, str]:
    """The settings the library reads (runtime.c); `original`: addresses of functions to run as the ROM's own code."""
    return {"DECOMP_GBA_COUNTS": str(Path(out) / "counts.txt"),
            "DECOMP_GBA_ORIGINAL": ",".join(f"{a:08x}" for a in sorted(original)),
            # gba-recomp then looks for a library under another name than the ROM-only mode's (its main.rs, cache key),
            # so the two never replace each other. It changes nothing else about a library that's already made
            "RECOMP_EWRAM": "1"}


def play_rom(rom: Path, out: Path) -> Path:
    """The ROM as Play names it, a link in the build folder, so that gba-recomp keeps this mode's save there, not beside the
    ROM where the ROM-only mode keeps its own (it derives the save's name from the ROM's). The first time, the save so far
    is copied over; from then on the two go their own ways, and neither overwrites the other."""
    rom, out = Path(rom).resolve(), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    (out / ".gitignore").write_text("*\n", encoding="utf-8")  # the ROM's link, or its copy: never committed
    link = out / "game.gba"
    link.unlink(missing_ok=True)
    try:
        link.symlink_to(rom)
    except OSError:  # (Windows without the right to make links)
        try:
            os.link(rom, link)
        except OSError:
            shutil.copyfile(rom, link)
    save, old = link.with_suffix(".sav"), rom.with_suffix(".sav")
    if not save.exists() and old.is_file():
        shutil.copyfile(old, save)
    return link


def offer_library(rom: Path, out: Path, log=print, translated: bool = False) -> None:
    """Put the library where gba-recomp's Play looks for one, a link (a copy on Windows, where links need rights)."""
    cache = recomp.cache_folder()
    cache.mkdir(parents=True, exist_ok=True)
    built = library(out, translated).resolve()
    place = cache / f"{hashlib.sha256(Path(rom).read_bytes()).hexdigest()}-e{built.suffix}"
    if place.exists() and not place.is_symlink() and not place.with_name(place.name + ".decompdecomp").exists():
        raise BuildError(f"gba-recomp already has a translation of its own at {place}, which it would play instead of "
                         "your C: move that file away, then play again.")
    place.unlink(missing_ok=True)
    try:
        place.symlink_to(built)
    except OSError:
        shutil.copyfile(built, place)
        place.with_name(place.name + ".decompdecomp").touch()


def play_command(program: Path, rom: Path) -> list[str]:
    return recomp.play_command(program, rom)


def loaded(output: str) -> bool:
    """Whether what the game wrote says the library was loaded: a label file of the user's own makes gba-recomp look
    elsewhere, and it would play the ROM alone without saying so."""
    return any(line.startswith(READY) and "run from the project's C" in line for line in output.splitlines())


