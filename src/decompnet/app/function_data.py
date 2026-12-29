"""Data the split listed under a function's name.

Overlays share addresses, and the split has one name for each: a load or store in one overlay at an address where
another overlay has a function reads `%lo(thatFunction+0x58)($v0)`. No function reads or writes its data through
another's code, but m2c took the name at its word and drafted two globals as `M2C_FIELD(&thatFunction, s32 *, 0x48)`:
GCC then keeps `&thatFunction` in a register, where the game's two separate globals are loaded each time (a Tarzan
overlay function went from 2001 to 1270 by naming them, and matched). Here such an access is given the address's own
name before anything drafts from the listing. The name links to the same address, so no byte of a candidate that used
either name differs."""
from __future__ import annotations

import re

_ACCESS = re.compile(r'\b(?:l[bhwd]u?|lw[lr]|ld[lr]|s[bhwd]|sw[lr]|sd[lr]|[ls][wd]c[12])[ \t]+\$\w+[ \t]*,[ \t]*'
                     r'%lo\([ \t]*([A-Za-z_]\w*)[ \t]*(?:\+[ \t]*(0x[0-9A-Fa-f]+|\d+))?[ \t]*\)')


def named(asm: str, symbols) -> str:
    """`asm` with each address it loads or stores through a function's name written under the address's own name
    (`D_80246DA0`, or the data symbol already there)."""
    renames = {}
    for match in _ACCESS.finditer(asm or ''):
        symbol = symbols.by_name.get(match[1])
        if symbol is None or symbol.kind != 'func':
            continue
        address = symbol.address + int(match[2] or '0', 0)
        there = symbols.by_addr.get(address)
        renames[match[1], match[2]] = there.name if there is not None and there.kind != 'func' else f'D_{address:08X}'
    for (name, offset), data in renames.items():
        plus = rf'[ \t]*\+[ \t]*{re.escape(offset)}' if offset else ''
        asm = re.sub(rf'%(hi|lo)\([ \t]*{name}{plus}[ \t]*\)', lambda m, data=data: f'%{m[1]}({data})', asm)
    return asm
