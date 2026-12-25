"""The address a label's name carries, for saved C that doesn't match.

A machine draft names what it reads by where it is: `_0801XXXX` for a word of a literal pool, `D_`/`gUnk_` for data. The
project has no symbol for most of them, but the name says the address, and what the C does with it says what is there.
Only for C that isn't matched: matched C links with the project's own names.
"""
from __future__ import annotations

import re

_NAME = re.compile(r"(?:_|D_|gUnk_|sUnk_|unk_|sub_)0?([238][0-9A-Fa-f]{6})")


def address(name: str) -> int | None:
    """The address in `name`, when it is one of the cartridge or of RAM."""
    if not (found := _NAME.fullmatch(name)):
        return None
    at = int(found[1], 16)
    ranges = ((0x02000000, 0x02040000), (0x03000000, 0x03008000), (0x08000000, 0x0E000000))
    return at if any(lo <= at < hi for lo, hi in ranges) else None


def resolver(resolve):
    """`resolve` (a project's names), falling back to the address in the name."""
    return lambda name: found if (found := resolve(name)) is not None else address(name)
