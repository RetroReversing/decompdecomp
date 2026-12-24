"""The ROM's own code, translated, under the matched C: what a function without C runs as, instead of being interpreted.

gba-recomp's Recompile (consoles/gba/recomp.py) leaves the C it translated the ROM into in the project's build/gba-recomp
folder. Its blocks and the matched C's go into one library (runtime.c): the C's where a function has C, the translation
everywhere else, so switching a function to the ROM's code switches it to its translation.

One thing has to change in the translation. It jumps straight from block to block inside a group (emit.rs, chain_groups),
a call among them, which would pass the C by: each such jump to a function that runs from C goes back to the machine
instead, which looks the address up as for any other.

The result is made from the user's ROM. It is only ever in the project's own build, never in an export (export.py).
"""
from __future__ import annotations

import re
from pathlib import Path

# a jump between blocks of one group; the `case` lines of a group's entry switch are not one
_JUMP = re.compile(r"^(?P<lead>(?![ \t]*case ).*?)goto L_(?P<at>[0-9a-f]{8})_(?P<mode>[ta]);", re.M)


def units(folder: Path) -> list[Path]:
    """The translated units of the last Recompile, in order."""
    return sorted(Path(folder).glob("*.c"), key=lambda p: (len(p.name), p.name))


def patch(text: str, keys: set[int]) -> str:
    """`text` with every jump to one of `keys` (a function's address, bit 0 set for Thumb) returned to the machine."""
    if len(_JUMP.findall(text)) + len(re.findall(r"^[ \t]*case .*goto L_", text, re.M)) != len(re.findall(r"\bgoto\b", text)):
        raise ValueError("the translation jumps between blocks in a way this doesn't know")

    def back(found) -> str:
        key = int(found["at"], 16) | (found["mode"] == "t")
        return f"{found['lead']}return 0x{key:08x}u;" if key in keys else found[0]

    return _JUMP.sub(back, text)


def count(last: str) -> int:
    """How many blocks the last unit's table lists."""
    found = re.search(r"rcg_block_count = (\d+);", last)
    if not found:
        raise ValueError("the translation has no block table")
    return int(found[1])
