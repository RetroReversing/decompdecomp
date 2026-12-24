"""Check shiftability for the GBA (app/shiftability_check.py): the `Console.shiftability` part.

A shifted ROM runs in the reference emulator (`Console.emulator`) beside the original for the same number of frames.
At chosen frames two things must agree: the picture on the 240x160 screen, and the game's RAM (EWRAM and IWRAM), where a
word may differ only by being an address into what the padding moved, and a moved variable is read where it went.
RAM is what tells a game that crashed to a blank screen, or never draws, from one that runs.
"""

from __future__ import annotations

import re
from pathlib import Path

SECTIONS = ("text", "rodata", "bss")  # what export_build.py's `shift` can pad
SUFFIX = ".gba"
WIDTH, HEIGHT = 240, 160
MOMENTS = 12  # frames compared, spread from the first second to the end of the run
RAM = (0x02000000, 0x03000000)  # the regions of a dump that are compared: EWRAM and IWRAM
STACKS = 0x03007000  # where IWRAM's variables end and the stacks begin (export_build.py's RAM_REGIONS)
_ADDR_RE = re.compile(r"(?:0[xX]|(?:PC|pc|addr|at)\s*[=:]\s*(?:0[xX])?)(0[238][0-9A-Fa-f]{6})\b")


def missing(console) -> str | None:
    """Why the check can't run on this computer, or None."""
    if console.emulator.installed() is None:
        return "The Game Boy Advance reference emulator isn't installed: install mGBA under Compilers & tools → Tools."
    return None


def export(net, slug: str, out: Path, console, log) -> None:
    from ...network import NetworkError

    if not console.export_project(net, slug, out, log=log)["identical"]:
        raise NetworkError("The exported tree doesn't rebuild the game byte for byte, so a shifted build of it would "
                           "show nothing: use Export project and fix what it reports first.")


def points(frames: int) -> list[int]:
    first = min(60, frames)
    return sorted({first + i * (frames - first) // (MOMENTS - 1) for i in range(MOMENTS)})


def fault_addresses(errors: list[str]) -> list[int]:
    return list(dict.fromkeys(int(m.group(1), 16) for line in errors or () for m in _ADDR_RE.finditer(line)))


def _shift_at(addr: int, ranges) -> int:
    return next((delta for low, high, delta in ranges if low <= addr < high), 0)


def ram_differences(original: bytes, shifted: bytes, regions, ranges) -> tuple[int, int | None]:
    """(how many words of RAM differ, the first one's address in the original). `regions`: the dump's
    (address, size, offset) list; `ranges`: build.py's (from, to, delta) of what moved."""
    count, first = 0, None
    for address, size, offset in regions:
        if address not in RAM:
            continue
        ours = memoryview(original)[offset:offset + size].cast("I")
        theirs = memoryview(shifted)[offset:offset + size].cast("I")
        # A region repeats up the address space, so a variable a program links past its end sits in the region too
        mirrored = any(address + size <= low < address + 0x1000000 or address < low < address + size < high
                       for low, high, _ in ranges)
        for index, value in enumerate(ours):
            at = address + index * 4
            delta = _shift_at(at, ranges) or (_shift_at(at + size, ranges) if mirrored else 0)
            # empty memory above the variables has nowhere to go: what is there after the move is the stack
            if not value and delta and address == STACKS & 0xFF000000 and at + delta >= STACKS:
                continue
            moved = index + delta // 4  # (a variable that moved is read where it went)
            if moved >= len(theirs):
                if not mirrored:
                    continue
                moved %= len(theirs)
            now = theirs[moved]
            if now != value and now != value + _shift_at(value & ~1, ranges):
                count += 1
                first = at if first is None else first
    return count, first


def picture(raw: bytes) -> list[tuple[int, int, int]]:
    """The emulator's frame (240x160 RGB555, little-endian) as RGB pixels."""
    if len(raw) != WIDTH * HEIGHT * 2:
        raise ValueError(f"a frame of {len(raw)} bytes, not the {WIDTH * HEIGHT * 2} of {WIDTH}x{HEIGHT}")
    return [tuple((v >> s & 31) * 255 // 31 for s in (0, 5, 10)) for v in memoryview(raw).cast("H")]


class Session:
    """One check's runs: each image for the same frames of the same input, its RAM and picture kept at each."""

    def __init__(self, console, work: Path, *, inputs: str, tolerance: int, stop, log):
        self.emulator, self.inputs, self.tolerance, self.stop = console.emulator, inputs, tolerance, stop
        log("Running the original ROM in the emulator...")

    def run(self, rom: Path, chosen: list[int], folder: Path, run_info: dict | None = None):
        dumps = {n: folder / f"ram_{n}.bin" for n in chosen}
        pictures = {n: folder / f"frame_{n}.rgb555" for n in chosen}
        for path in (*dumps.values(), *pictures.values()):
            path.unlink(missing_ok=True)
        run = self.emulator.run(rom, max(chosen) + 1, inputs=self.inputs, dumps=dumps, pictures=pictures, stop=self.stop)
        if run_info is not None:
            run_info.update(vis=run.vis, timed_out=bool(run.timed_out), errors=list(run.errors)[:20])
        # kept in memory: the run's folder is cleared once it has been compared
        return {n: (dumps[n].read_bytes(), pictures[n].read_bytes()) for n in chosen
                if dumps[n].is_file() and pictures[n].is_file()}

    def compare(self, baseline, shifted, chosen: list[int], work: Path, out: Path, *, prefix: str,
                info: dict) -> list[dict]:
        from ...port import frame_compare as images

        ranges = [tuple(r) for r in info.get("moved_ranges") or ()]
        out.mkdir(parents=True, exist_ok=True)
        results = []
        for n in chosen:
            if self.stop():
                break
            if n not in baseline or n not in shifted:
                results.append({"task": n, "missing": "baseline" if n not in baseline else "shifted"})
                continue
            (ram, frame), (ram_after, frame_after) = baseline[n], shifted[n]
            a, b = picture(frame), picture(frame_after)
            differ = 100.0 * sum(p != q for p, q in zip(a, b)) / len(a)
            near = images.unmatched(a, b, WIDTH, HEIGHT, self.tolerance) if differ and self.tolerance else None
            words, at = ram_differences(ram, ram_after, self.emulator.REGIONS, ranges)
            result = {"task": n, "image": 0, "differ_pct": round(differ, 3),
                      "near_pct": None if near is None else round(near, 3),
                      "blank": len(set(a)) == 1 and len(set(b)) == 1, "ram_differ": words}
            if words:
                result["ram_at"] = f"0x{at:08X}"
            if differ:
                result["file"] = f"{prefix}frame{n:06d}.png"
                images.side_by_side(out / result["file"], [(WIDTH, HEIGHT, a), (WIDTH, HEIGHT, b),
                                                           (WIDTH, HEIGHT, images.difference(a, b))])
            results.append(result)
        return results
