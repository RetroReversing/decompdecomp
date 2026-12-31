"""What a listing does, counted, for app/wrong_program.py's check where the code can't be run.

Only what the function does to the outside: its callees, and its stores outside the frame by width and place (with the
constant stored, where it is one), and its unaligned copies (lwl, swl and their 64-bit kin), which a compiler writes for
nothing else: a fit that blanked two such statements left every call and store outside the frame as it was. Constants, addresses read, arguments and branches were tried too and refused a fifth
to a quarter of rewrites that did the same: compilers reshuffle them.
"""
from __future__ import annotations

from collections import Counter

from .mips_flow import Flow


def read(code: bytes, refs: dict, name_of, big: bool, vram: int = 0) -> Counter:
    """`refs`: byte offset -> (relocation type, symbol or address, addend). `name_of(symbol)`: the same key for a name
    and its address. Keys start with their category."""
    words = [int.from_bytes(code[i:i + 4], 'big' if big else 'little') for i in range(0, len(code) - 3, 4)]
    refs = {offset // 4: ref for offset, ref in refs.items()}
    out: Counter = Counter()
    flow = Flow(words, refs, '')
    for i, word in enumerate(words):
        op, funct = word >> 26, word & 63
        if op == 3 or op == 2 and i in refs:
            callee = name_of(refs[i][1] if i in refs else (word & 0x3ffffff) << 2 | 0x80000000)
            if isinstance(callee, str) and 'UNALIGNED' in callee:  # (m2c's macro, undefined: the copy it stands for)
                out['unaligned', 'load'] += 1
            else:
                out['call', callee] += 1
        elif op == 0 and funct == 9:
            out['call', None] += 1
        elif op in (34, 26):  # lwl, ldl
            out['unaligned', 'load'] += 1
        elif op in (42, 44):  # swl, sdl
            out['unaligned', 'store'] += 1
    for (size, _), base, offset, value in flow.stores.values():
        if base[0] == 'frame':
            continue
        if base[0] == 'address':
            at = name_of(base[1])
            place = at + base[2] + offset & 0xffffffff if isinstance(at, int) else (at, base[2] + offset)
        elif base[0] == 'int':
            place = base[1] + offset & 0xffffffff
        else:
            place = 'through', offset
        out['store', size, place] += 1
        if value and value[0] == 'int':
            out['stored', size, offset, value[1]] += 1
    return out
