"""Hand-written leaf functions that only a known compiler gives away: GCC takes $v0 and $v1 first.

`mips.asm_reason` can't use this, as it doesn't know the compiler. IDO starts its temporaries at $t6 and keeps variables in
$a2, $a3, $t0, ..., so a leaf that works in those and leaves $v0/$v1 alone may well be IDO's C. GCC hands registers out by
number, so its first free one is $v0: of the 29,439 leaves matched with a GCC in 159 N64 games, none that uses a $t
register leaves $v0 and $v1 out. Only for o32: EABI passes arguments in $t0-$t3.
"""

from . import mips

JAL, JALR = 3, 9
ARGUMENTS = frozenset({4, 5, 6, 7})
TEMPORARIES = frozenset({8, 9, 10, 11, 12, 13, 14, 15, 24, 25})
IDO_FIRST = frozenset({14, 15})  # libultra in a GCC game is still IDO's: its first temporary is $t6, then $t7
RESULTS = frozenset({2, 3})
FEWEST_REGISTERS = 4  # fewer working registers than this is a stub, which proves little

REASON = ("a leaf function that works in the $t registers and never uses $v0/$v1: GCC, this function's compiler, gives out "
          "$v0 and $v1 first, so this is hand-written assembly")


def reason(code: bytes, big_endian: bool) -> str | None:
    """Why this whole function isn't the C of an o32 GCC, or None."""
    order = "big" if big_endian else "little"
    words = [int.from_bytes(code[at:at + 4], order) for at in range(0, len(code) - 3, 4)]
    if words.count(mips.JR_RA) != 1:  # none: a piece of a function; two: maybe two functions
        return None
    used: set[int] = set()
    first = None
    for word in words:
        if word >> 26 == JAL or (word >> 26 == 0 and word & 0x3F == JALR):
            return None
        registers = mips._mips_uses(word)
        if registers is None:
            return None
        read, written = registers
        used |= read | written
        if first is None and (temporaries := written & TEMPORARIES):
            first = min(temporaries)
    if first is None or first in IDO_FIRST or used & RESULTS or len(used & (ARGUMENTS | TEMPORARIES)) < FEWEST_REGISTERS:
        return None
    return REASON
