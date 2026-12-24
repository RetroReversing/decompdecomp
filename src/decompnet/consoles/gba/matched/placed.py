"""Where the game keeps the data a matched function defines itself: its statics and constants (consoles/gba/matched).

Nothing is guessed. The function's own compiler builds its C again, and that object is linked at the function's address
as the judge does it (arch/arm.py): every reference into the object's own data must then be the address the game's code
has there. A symbol of the object is at that address less the reference's offset into it.
"""
from __future__ import annotations

import re
from io import BytesIO

from elftools.elf.elffile import ELFFile

from ....arch import arm
from .lower import Refused

_DATA = (".data", ".rodata", ".bss", "COMMON")


def places(obj: bytes, name: str, target: arm.ArmTarget, symbols, read) -> dict:
    """{"names": {static or constant: address}, "constants": [every address in read-only data its code refers to]}."""
    linked = arm.link(obj, name, target, symbols, read)
    if not linked.exact:
        raise Refused("its C no longer matches, so where its data is isn't shown")
    elf = ELFFile(BytesIO(obj))
    table = elf.get_section_by_name(".symtab")
    held: dict[str, list] = {}  # section -> [(offset, name)], the data's own symbols
    for symbol in table.iter_symbols():
        index = symbol["st_shndx"]
        if not isinstance(index, int) or not index or symbol["st_info"]["type"] in ("STT_SECTION", "STT_FILE", "STT_FUNC"):
            continue
        if symbol.name and not symbol.name.startswith(("$", ".")):
            held.setdefault(elf.get_section(index).name, []).append((symbol["st_value"], symbol.name))
    found: dict[str, set] = {}
    constants = set()
    for section, offsets in linked.placements.items():
        if not section.startswith(_DATA):
            continue
        for offset, address in offsets.items():
            if section.startswith(".rodata"):
                constants.add(address)
            if before := [(at, own) for at, own in held.get(section, []) if at <= offset]:
                at, own = max(before)
                found.setdefault(own, set()).add(address - (offset - at))
    names: dict[str, set] = {}
    for own, addresses in found.items():
        # agbcc names a function's static `count.3`; two of one name (two blocks') can't be told apart
        names.setdefault(re.sub(r"(?:\.\d+)+$", "", own), set()).update(addresses)
    return {"names": {n: a.pop() for n, a in names.items() if len(a) == 1}, "constants": sorted(constants)}
