"""Raw code straight after a mapped range that is the rest of the same program.

A game's overlays share RAM, so a later stretch of a long overlay overlaps the RAM of another one. The first segment
search rejects it for that, and only the first stretch's address is corrected afterwards: a racing game's race overlay
stopped a third of the way in, and 1,100 of its functions stayed raw bytes. Here a stretch is taken only when its own
calls put it at exactly the address the range before it implies."""

from __future__ import annotations

import struct

from ...arch.mips import jal_targets, place


def continued(rom: bytes, segments, check=lambda: None) -> list[tuple[int, int, int]]:
    """(rom_start, rom_end, vram) of the code that continues each of `segments` (rom_start, rom_end, vram)."""
    from .code import KSEG0, REGIONS, code_stretches

    def words(lo, hi):
        return struct.unpack_from(f">{(hi - lo) // 4}I", rom, lo)

    size = len(rom) & ~3
    segments = sorted(segments)
    calls = [target for lo, hi, _ in segments for target in jal_targets(words(lo, hi), KSEG0)]
    loaded = [(vram, vram + hi - lo) for lo, hi, vram in segments]
    found = []
    for lo, hi, vram in segments:
        following = min((start for start, _, _ in segments if start >= hi), default=size)
        end = hi
        while end < following:
            check()
            stretch = next(iter(code_stretches(rom, end, following)), None)
            if stretch is None:
                break
            body = place(rom, *stretch, end, calls, loaded, REGIONS)
            if not body or body[2] - body[0] != vram - lo or not end < body[1] <= following:
                break
            end = body[1]
        if end > hi:
            found.append((hi, end, vram + hi - lo))
    return found
