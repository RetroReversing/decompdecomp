"""$gp-relative accesses of a MIPS game, named (PlayStation's splat does it at import; the N64's listing has raw offsets).

`lw $a0, 0xAD4($gp)` reads a global; left as a number, a draft writes it `M2C_FIELD(saved_reg_gp, s32 *, 0xAD4)` and reads
a local nobody sets, and nothing says which global it is (~1,430 functions in three N64 games).
"""
from __future__ import annotations

import re

_ACCESS = re.compile(r'(?<![\w%])(-?(?:0x[0-9A-Fa-f]+|\d+))\(\$gp\)')
_ADDRESS = re.compile(r'(\baddiu\s+\$\w+\s*,\s*\$gp\s*,\s*)(-?(?:0x[0-9A-Fa-f]+|\d+))\b')


def named(asm: str, gp: int, name_at) -> str:
    """The listing with each `offset($gp)` written `%gp_rel(symbol)($gp)`, as a split that knew $gp writes it.
    `name_at(address)`: (the symbol holding it, how far into it)."""
    def symbol(offset: str) -> str:
        name, into = name_at((gp + int(offset, 0)) & 0xffffffff)
        return f'%gp_rel({name}{f" + 0x{into:X}" if into else ""})'
    asm = _ACCESS.sub(lambda m: f'{symbol(m[1])}($gp)', asm)
    return _ADDRESS.sub(lambda m: m[1] + symbol(m[2]), asm)


def raw(asm: str) -> bool:
    """Whether the listing still has offsets from $gp to name."""
    return bool(_ACCESS.search(asm) or _ADDRESS.search(asm))


def used(asm: str) -> bool:
    return raw(asm) or '%gp_rel(' in asm
