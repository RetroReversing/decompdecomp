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
LEFTOVERS = 16  # differing RAM words looked into for being what a moved address left behind: more is not that
STACKS = 0x03007000  # where IWRAM's variables end and the stacks begin (export_build.py's RAM_REGIONS)
_ADDR_RE = re.compile(r"(?:0[xX]|(?:PC|pc|addr|at)\s*[=:]\s*(?:0[xX])?)(0[238][0-9A-Fa-f]{6})\b")


def missing(console) -> str | None:
    """Why the check can't run on this computer, or None."""
    if console.emulator.installed() is None:
        return "The Game Boy Advance reference emulator isn't installed: install mGBA under Compilers & tools → Tools."
    return None


def export(net, slug: str, out: Path, console, log, *, inputs: str = "", frames: int = 0, stop=lambda: False) -> None:
    from ...network import NetworkError
    from . import observed

    # what this check's own run uses as an address is a name before anything moves (observed.py)
    proj = net._project(slug)
    root = Path(proj["root"])
    rom = root / net.cfg(proj)["rom"]["file"]
    observed.words(root, rom, rom.read_bytes(), inputs=inputs, frames=frames or observed.FRAMES, stop=stop, log=log)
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


def ram_differences(original: bytes, shifted: bytes, regions, ranges,
                    found: list | None = None) -> tuple[int, int | None]:
    """(how many words of RAM differ, the first one's address in the original). `regions`: the dump's
    (address, size, offset) list; `ranges`: build.py's (from, to, delta) of what moved. `found` is given each as
    (address, where it is in the shifted game, the word there, the word here)."""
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
                if found is not None and len(found) <= LEFTOVERS:
                    found.append((at, address + moved * 4, value, now))
    return count, first


def last_writes(hits, before: int) -> dict[int, tuple[int, int, int]]:
    """byte address -> (the value stored there last before frame `before`, its width, which of its bytes)."""
    from .emulator import _canonical

    out = {}
    for hit in hits:
        if hit.vi >= before or not hit.width:
            continue
        start = _canonical(hit.address & ~(hit.width - 1))
        for index in range(hit.width):
            out[start + index] = (hit.value, hit.width, index)
    return out


def left_by_a_moved_address(word: tuple, ours: dict, theirs: dict, ranges) -> bool:
    """Whether a RAM word that differs (address, address in the shifted game, the two words) differs only in bytes of
    an address that moved: each differing byte was last written, in both games, as part of a whole-word store of one
    pointer that reads higher by what it moved (so it was right), and later writes replaced the rest of it. A union
    reused for a byte keeps the other three."""
    at, there, value, now = word
    for index in range(4):
        old, new = value >> 8 * index & 0xFF, now >> 8 * index & 0xFF
        if old == new:
            continue
        a, b = ours.get(at + index), theirs.get(there + index)
        if not a or not b or a[1:] != b[1:] or a[1] != 4:
            return False
        delta = _shift_at(a[0] & ~1, ranges)
        if not delta or b[0] != a[0] + delta or a[0] >> 8 * a[2] & 0xFF != old or b[0] >> 8 * b[2] & 0xFF != new:
            return False
    return True


def copied_from_what_stayed(word: tuple, copies, image: bytes, moved: bytes, ranges, before: int) -> bool:
    """Whether a RAM word that differs is a copy the game made of its own ROM, from a place that didn't move, of a word
    the shifted build itself wrote differently: code copied to RAM whose branches and names reach what did move. Each
    game then holds exactly what its own ROM has there."""
    from .emulator import _canonical

    at, there, value, now = word
    if at != there:
        return False
    for copy in copies:
        off = at - _canonical(copy.destination)
        source = copy.source + off
        if copy.vi >= before or not 0 <= off <= copy.bytes - 4 or _shift_at(source, ranges) or _shift_at(source + 3, ranges):
            continue
        start = source - 0x08000000
        if 0 <= start <= min(len(image), len(moved)) - 4:
            return (int.from_bytes(image[start:start + 4], "little") == value
                    and int.from_bytes(moved[start:start + 4], "little") == now)
    return False


def picture(raw: bytes) -> list[tuple[int, int, int]]:
    """The emulator's frame (240x160 RGB555, little-endian) as RGB pixels."""
    if len(raw) != WIDTH * HEIGHT * 2:
        raise ValueError(f"a frame of {len(raw)} bytes, not the {WIDTH * HEIGHT * 2} of {WIDTH}x{HEIGHT}")
    return [tuple((v >> s & 31) * 255 // 31 for s in (0, 5, 10)) for v in memoryview(raw).cast("H")]


class Session:
    """One check's runs: each image for the same frames of the same input, its RAM and picture kept at each."""

    def __init__(self, console, work: Path, *, inputs: str, tolerance: int, stop, log):
        self.emulator, self.inputs, self.tolerance, self.stop = console.emulator, inputs, tolerance, stop
        self.roms: dict[Path, Path] = {}  # a run's folder -> the image it ran
        log("Running the original ROM in the emulator...")

    def run(self, rom: Path, chosen: list[int], folder: Path, run_info: dict | None = None):
        dumps = {n: folder / f"ram_{n}.bin" for n in chosen}
        pictures = {n: folder / f"frame_{n}.rgb555" for n in chosen}
        for path in (*dumps.values(), *pictures.values()):
            path.unlink(missing_ok=True)
        self.roms[Path(folder)] = Path(rom)
        run = self.emulator.run(rom, max(chosen) + 1, inputs=self.inputs, dumps=dumps, pictures=pictures, stop=self.stop)
        if run_info is not None:
            run_info.update(vis=run.vis, timed_out=bool(run.timed_out), errors=list(run.errors)[:20])
        # kept in memory: the run's folder is cleared once it has been compared
        return {n: (dumps[n].read_bytes(), pictures[n].read_bytes(), Path(folder)) for n in chosen
                if dumps[n].is_file() and pictures[n].is_file()}

    def offenders(self, rom: Path, original: Path, info: dict, frames: int, functions) -> list[dict]:
        """The addresses the shifted game used that were left behind, first first: the words of its ROM that still
        read as in your copy, point into what moved, and were read through or jumped to (emulator/addresses.h).
        `functions`: (address, size, name) of the project's, to say which one used each."""
        ranges = [tuple(r) for r in info.get("moved_ranges") or ()]
        if not ranges:
            return []
        moved, image, ours = rom.read_bytes(), original.read_bytes(), 0x08000000
        run = self.emulator.run(rom, frames, inputs=self.inputs, addresses=True, stop=self.stop)

        def back(address: int) -> int:
            """Where a place in the shifted image is in yours."""
            return next((address - delta for low, high, delta in ranges if low + delta <= address < high + delta),
                        address)

        def named(address: int) -> str:
            return next((name for start, size, name in functions if start <= address < start + max(size, 2)),
                        f"0x{address:08X}")

        out = []
        for use in run.used:
            was, now = back(use.origin) - ours, use.origin - ours
            if not 0 <= was <= len(image) - 4 or now > len(moved) - 4 or moved[now:now + 4] != image[was:was + 4]:
                continue
            if not _shift_at(use.value & ~1, ranges):
                continue
            user = named(back(use.pc))
            out.append({"name": user, "address": f"0x{was + ours:08X}",
                        "kind": f"used by {user} at frame {use.vi}: the word at 0x{was + ours:08X} still says "
                                f"0x{use.value:08X}, which moved"})
        return out[:20]

    def compare(self, baseline, shifted, chosen: list[int], work: Path, out: Path, *, prefix: str,
                info: dict) -> list[dict]:
        from ...port import frame_compare as images

        ranges = [tuple(r) for r in info.get("moved_ranges") or ()]
        out.mkdir(parents=True, exist_ok=True)
        results, differing = [], {}
        for n in chosen:
            if self.stop():
                break
            if n not in baseline or n not in shifted:
                results.append({"task": n, "missing": "baseline" if n not in baseline else "shifted"})
                continue
            (ram, frame, ran), (ram_after, frame_after, ran_after) = baseline[n], shifted[n]
            a, b = picture(frame), picture(frame_after)
            differ = 100.0 * sum(p != q for p, q in zip(a, b)) / len(a)
            near = images.unmatched(a, b, WIDTH, HEIGHT, self.tolerance) if differ and self.tolerance else None
            found: list = []
            words, at = ram_differences(ram, ram_after, self.emulator.REGIONS, ranges, found)
            if words and words <= LEFTOVERS:
                differing[n] = (found, self.roms[ran], self.roms[ran_after])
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
        self.explain(differing, results, ranges)
        return results

    def explain(self, differing: dict, results: list[dict], ranges) -> None:
        """Take out of each moment's RAM differences what a moved address left behind (`left_by_a_moved_address`),
        which only the writes themselves can show: both games run again, watching those words."""
        if not differing or not ranges:
            return
        before = max(differing)
        words = list(dict.fromkeys((at, there) for found, _, _ in differing.values() for at, there, _, _ in found))
        if len(words) > LEFTOVERS:
            return
        _, rom, rom_after = differing[before]
        writes, copies = [], []
        for image, watched in ((rom, [at for at, _ in words]), (rom_after, [there for _, there in words])):
            run = self.emulator.run(image, before, inputs=self.inputs, watches=[(a, 4) for a in watched],
                                    max_hits=200_000, stop=self.stop, addresses=not writes)
            if run.timed_out or len(run.hits) >= 200_000:
                return  # (not all the writes are known: nothing is explained away)
            writes.append(run.hits)
            copies += run.copies
        images = rom.read_bytes(), rom_after.read_bytes()
        for result in results:
            n = result["task"]
            if n not in differing:
                continue
            ours, theirs = (last_writes(hits, n) for hits in writes)
            kept = [word for word in differing[n][0] if not left_by_a_moved_address(word, ours, theirs, ranges)
                    and not copied_from_what_stayed(word, copies, *images, ranges, n)]
            if left := len(differing[n][0]) - len(kept):
                result["ram_leftover"] = left
                result["ram_differ"] = len(kept)
                if kept:
                    result["ram_at"] = f"0x{kept[0][0]:08X}"
                else:
                    result.pop("ram_at", None)
