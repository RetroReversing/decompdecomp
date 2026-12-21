"""The game's own table of its overlays: where each one is in the ROM, where it loads and where its data ends.

A linker script names each overlay's ROM range and RAM range, and the game's loader keeps them in a record of five
consecutive words: {ROM start, ROM end, load address, end of the loaded bytes, end of its .bss}. Records are found by
their shape, wherever they lie in the memory that is always loaded: a racing game keeps other words between them, at
no fixed distance. The shape alone is strong (as many bytes in the ROM as in RAM), but a table is believed only when
the overlays' own calls agree with it: at the address a record gives, they land on the overlay's function starts.
One field order only: with several, the same words could be read as two different records.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass

from ...arch.mips import JR_RA, is_frame

_MIN_CALLS = 8    # different functions called at the right address, in the whole table
_MIN_RECORD = 3   # and in each of the two overlays that must show it by themselves


@dataclass(frozen=True)
class Record:
    start: int      # ROM
    end: int
    vram: int       # where `start` is loaded; the loaded bytes end at vram + end - start
    bss_end: int

    @property
    def vram_end(self) -> int:
        return self.vram + self.end - self.start


def shaped(image: bytes, resident) -> list[Record]:
    """Every record-shaped run of words in the `resident` ranges (rom_start, rom_end, vram). None when two of them
    share a ROM byte, or one names bytes that are always loaded: then the words aren't a table of overlays."""
    found = set()
    for lo, hi, _ in resident:
        lo, hi = (lo + 3) & ~3, min(hi, len(image)) & ~3
        words = struct.unpack_from(f'>{max(0, hi-lo)//4}I', image, lo)
        for i in range(len(words)-4):
            vram = words[i+2]
            if not 0x80000400 <= vram < 0x80800000 or vram % 4:
                continue
            start, end, _, loaded, bss = words[i:i+5]
            if (0x1000 <= start < end <= len(image) and not (start | end) % 4 and loaded-vram == end-start
                    and loaded <= bss <= 0x80800000):
                found.add(Record(start, end, vram, bss))
    rows = sorted(found, key=lambda row: (row.start, row.end, row.vram))
    if (any(a.end > b.start for a, b in zip(rows, rows[1:]))
            or any(row.start < hi and lo < row.end for row in rows for lo, hi, _ in resident)):
        return []
    return rows


def calls(image: bytes, row: Record) -> tuple[int, int]:
    """(different functions the overlay calls at its own addresses, how many of them are function starts there)."""
    words = struct.unpack_from(f'>{(row.end-row.start)//4}I', image, row.start)
    starts = {row.vram + 4*i for i, word in enumerate(words)
              if is_frame(word) or i >= 2 and words[i-2] == JR_RA and word}
    # A bank can hold as much data as code, where any word may read as a call: only those before its last return count.
    last = next((i for i in range(len(words)-1, -1, -1) if words[i] == JR_RA), 0)
    called = {0x80000000 | ((word & 0x03ffffff) << 2) for word in words[:last+1] if word >> 26 == 3}
    inside = {target for target in called if row.vram <= target < row.vram_end}
    return len(inside), len(inside & starts)


def read(image: bytes, resident) -> list[Record]:
    """The overlays of a table the code itself corroborates, or none. An overlay without calls of its own (one screen,
    or data only) is covered by the others' evidence; one whose calls contradict its record discredits the table."""
    rows = shaped(image, resident)
    if len(rows) < 2:
        return []
    counts = [calls(image, row) for row in rows]
    if any(inside >= _MIN_RECORD and 4*landed < 3*inside for inside, landed in counts):
        return []
    proven = [landed for _, landed in counts if landed >= _MIN_RECORD]
    return rows if len(proven) >= 2 and sum(proven) >= _MIN_CALLS else []


def rebase(found, records) -> tuple[list[tuple[int, int, int]], set[int]]:
    """`found` (rom_start, rom_end, vram) with every range inside a record at the address the record gives, cut where
    an overlay starts or ends, and the starts of those ranges."""
    result, owned = [], set()
    for lo, hi, vram in found:
        cuts = sorted({lo, hi} | {at for row in records for at in (row.start, row.end) if lo < at < hi})
        for start, end in zip(cuts, cuts[1:]):
            row = next((row for row in records if row.start <= start < row.end), None)
            result.append((start, end, row.vram+start-row.start if row else vram+start-lo))
            if row:
                owned.add(start)
    return sorted(result), owned
