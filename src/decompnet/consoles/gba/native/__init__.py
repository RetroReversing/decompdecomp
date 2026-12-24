"""A GBA game compiled for this computer itself: the GBA's `Console.native_port` part (docs/PORTING.md, "GBA: a native port").

No processor is emulated and none of the ROM's code runs. The project's C is compiled directly for this 64-bit computer, with its
pointers, and the console around it is a hardware layer: mGBA's picture, sound, DMA, timers and saves (MPL-2.0), called as a library,
and runtime.c for interrupts and BIOS calls. The user's ROM is read for its data when the game plays; no file built here holds any of it.

A program can only be linked when everything the game's code reaches has C, so the check comes first and is useful alone:
which C doesn't compile for 64-bit, and what is still missing, by kind (pipeline.py, place.py).
"""
from __future__ import annotations

import json
import shutil
import time
from pathlib import Path

from .pipeline import OWN_C, STEPS, BuildError, Project, program, refusal
from .pipeline import build as _build

RUNTIME = "gba-native"
RUNTIME_NAME = "Native window"
RUNTIME_SUMMARY = "Graphics, sound, saves and controllers in a window of its own, with mGBA's hardware model. No BIOS file needed."
MODE_SUMMARY = ("Compiles your C for this computer's processor, with nothing emulating the console's. Everything the game's code reaches "
                "needs C first.")

__all__ = ["OWN_C", "STEPS", "BuildError", "Project", "build", "folder", "load", "play_command", "program", "refusal", "save"]


def folder(root: Path) -> Path:
    return Path(root) / "build" / "gba-native"


def load(root: Path) -> dict | None:
    """The last check's report for a project folder, or None."""
    try:
        return json.loads((folder(root) / "native.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def build(project: Project, out: Path, **how) -> dict:
    """Check the project and, when nothing is missing, link its program: the report, also kept in native.json."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "native.json").unlink(missing_ok=True)  # an interrupted check leaves no report
    result = {"checked_at": time.time(), **_build(project, out, **how)}
    pending = out / "native.json.pending"
    pending.write_text(json.dumps(result, indent=1), encoding="utf-8")
    pending.replace(out / "native.json")
    return result


def save(out: Path, rom: Path) -> Path:
    """This mode's own save, so no build can spoil another's; the first time, a copy of the ROM-only mode's (beside the ROM)."""
    kept, old = Path(out) / "game.sav", Path(rom).with_suffix(".sav")
    if not kept.exists() and old.is_file():
        shutil.copyfile(old, kept)
    return kept


def play_command(out: Path, rom: Path) -> list[str]:
    return [str(program(out, True)), str(rom), "--save", str(save(out, rom))]
