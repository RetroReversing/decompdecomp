"""What every link-and-compare judge shares: its verdict, and how much of the game's data a candidate must match.

The judge itself is the processor's (`rom/match.py` for MIPS, `arch/arm.py` for ARM and Thumb): it links a compiled
candidate at the function's address and compares the bytes. This module holds the result both return and the data
comparison both use, so a console can put its own judge behind the connector without importing another console's.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass(frozen=True)
class DataMismatch:
    address: int
    target: bytes
    candidate: bytes
    code_pointer_offsets: frozenset[int]


@dataclass
class LinkResult:
    candidate: Any | None  # canonical form, for the diff
    exact: bool
    problems: list[str] = field(default_factory=list)
    # data the candidate defines itself, as placed at the game's copy: section name -> {offset: address}
    placements: dict[str, dict[int, int]] = field(default_factory=dict)
    instructions_exact: bool | None = None
    linked_code: bytes | None = None  # fully relocated compiler instructions; diagnostics and rejudged matching-only entry exports
    data_mismatches: list[DataMismatch] = field(default_factory=list)
    # Required reads that the image could not supply; speculative placement probes are excluded.
    missing_data_reads: list[tuple[int, int]] = field(default_factory=list)
    required_data_reads: list[tuple[int, int, bytes | None]] = field(default_factory=list)
    # Calls resolved from this function's target may differ in another overlay.
    inferred_library_calls: dict[str, int] = field(default_factory=dict)


# Sections of the compiler's constants, read-only data a function loads (a section's name starts with one of these).
CONSTANT_SECTIONS = (".rodata", ".rdata", ".lit")


def layout_problems(elf, placed: dict[tuple[int, int], int], upper_only: set | frozenset = frozenset()) -> list[str]:
    """A writable section of a candidate's object is linked at one address: every datum in `placed` ((section index, offset)
    -> the game's address) must agree where its section starts. Placed one by one, statics named after the game's
    globals in another order each got the address their instruction wanted, and a program that read two of them in
    exchanged roles scored 0. `upper_only`: data whose address is known only to its upper half (a MIPS `%hi`).

    Constant sections are not held to one base: the original file keeps other functions' strings and constants in
    between, and pads them by where this function's start in it, so one function alone can't reproduce the gaps.
    Each of their data is compared with the ROM where the code reads it, and nothing writes it."""
    sections: dict[int, list[tuple[int, int]]] = {}
    for (shndx, off), addr in placed.items():
        sections.setdefault(shndx, []).append((off, addr))
    problems = []
    for shndx, rows in sorted(sections.items()):
        section = elf.get_section(shndx)
        if section.name.startswith(CONSTANT_SECTIONS):
            continue
        bases = {(addr - off) & 0xFFFFFFFF for off, addr in rows if (shndx, off) not in upper_only}
        if not bases or len(bases) == 1 and all(
                (next(iter(bases)) + off + 0x8000) >> 16 & 0xFFFF == (addr + 0x8000) >> 16 & 0xFFFF
                for off, addr in rows):
            continue
        at = ", ".join(f"+0x{off:X} at 0x{addr & 0xFFFFFFFF:08X}" for off, addr in sorted(rows)[:4])
        problems.append(f"no one address for {section.name} puts your data where the game's code reads it ({at}"
                        f"{', …' if len(rows) > 4 else ''}): declare the game's globals `extern` and keep your own "
                        f"data in the game's order")
    return problems


def _text(data: bytes) -> bool:
    return bool(data) and all(32 <= c < 127 or c in (9, 10, 13, 27) or c >= 0x80 for c in data)


def significant(mine: bytes, addr: int, width: int | None, next_start: Callable[[int], int | None]) -> int:
    """How many bytes of a datum the candidate defines (placed at the game's `addr`) must equal the game's.

    `width`: the bytes the code loads from it, when it only loads (a float, a word); that's all that counts.
    Otherwise (its address is used: a string, a table) the whole datum counts except alignment padding: zeros
    at its end where the game already keeps its next datum (`next_start(a)`: the first labelled address >= a),
    or after a C string's terminator. A compiler pads the same data differently next to other data."""
    if width:
        return min(len(mine), width)
    k = len(mine.rstrip(b"\0"))
    if k + 1 >= len(mine):
        return len(mine)
    nxt = next_start(addr + k + 1)  # past the last non-zero byte and one zero (a string's terminator)
    if nxt is not None and nxt < addr + len(mine):
        return nxt - addr
    if _text(mine[:k]):
        return k + 1
    return len(mine)
