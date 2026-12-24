"""Check shiftability for the N64 (app/shiftability_check.py): the `Console.shiftability` part.

A shifted ROM runs in the reversing emulator beside the original, and the graphics tasks both made at the same moments
are drawn by the port's renderer and compared (port/frame_compare.py), so a difference is the game's, never the
renderer's.
"""

from __future__ import annotations

from pathlib import Path

SECTIONS = ("text", "data", "rodata", "bss", "rom")  # what rom/export_build.py's `shift` can pad
SUFFIX = ".z64"


def available(console) -> bool:
    return console.emulator is not None


def missing(console) -> str | None:
    """Why the check can't run on this computer, or None."""
    if console.emulator.installed() is None:
        return "The reversing emulator isn't installed: install mupenRE under Compilers & tools → Tools."
    return None


def export(net, slug: str, out: Path, console, log) -> None:
    from ...rom.export import export_rom

    export_rom(net, slug, out, console, log)


def points(frames: int) -> list[int]:
    from ...app import picture_check

    return picture_check.points(frames)


def fault_addresses(errors: list[str]) -> list[int]:
    from ...app.shiftability_check import extract_fault_addresses

    return extract_fault_addresses(errors)


class Session:
    """One check's runs: the renderer built once, then each image run and compared with the original's run."""

    def __init__(self, console, work: Path, *, inputs: str, tolerance: int, stop, log):
        from ...port import frame_compare

        self.compare_with, self.inputs, self.tolerance, self.stop = frame_compare, inputs, tolerance, stop
        log("Building renderer and capturing baseline frames from the original ROM...")
        self.program = frame_compare.build(work)

    def run(self, rom: Path, chosen: list[int], folder: Path, run_info: dict | None = None):
        return self.compare_with.run_console(rom, chosen, self.inputs, folder, "frames", stop=self.stop,
                                             run_info=run_info)

    def compare(self, baseline, shifted, chosen: list[int], work: Path, out: Path, *, prefix: str,
                info: dict) -> list[dict]:
        return self.compare_with.compare_rom_dumps(self.program, baseline, shifted, chosen, work, out, prefix=prefix,
                                                   tolerance=self.tolerance, stop=self.stop)
