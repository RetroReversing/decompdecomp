"""Addresses a donor's C writes as numbers, moved to where the other function's relocations point.

`twins.rom_renames` swaps the names a donor's C uses, but matched C often writes an address as a number:
`base = (s8 *)0x03001A90;`. The copy kept the donor's address, so functions identical but for where their game put a
global stopped a word or two short: six Dogz functions with a matched Catz twin, byte-identical with this.
A proposal like every renaming: the judge decides.
"""
import re

LOWEST = 0x10000  # a smaller number is a count, a flag or an offset, not an address
REACH = 0x1000  # how far past a written base (`((Foo *)0x03001A90)->field`) the address the code loads may be
# What a number must follow for it to be read as a base rather than an exact address: a cast to a pointer
CAST = re.compile(r'\*\s*(?:(?:const|volatile)\s*)*\)\s*\(*\s*\Z')


def moved(source: str, pairs) -> str:
    """`source` with its number addresses changed. `pairs`: (the donor's address, the target's) for each aligned
    relocation. An address that stands for two in the target stays: which use is which can't be told here."""
    from .similar_matches import INTEGER, TOKENS

    found: dict[int, set[int]] = {}
    for old, new in pairs:
        found.setdefault(old, set()).add(new)
    if not any(news != {old} for old, news in found.items()):
        return source

    def other(value, before):
        for exact, bit in ((value, 0), (value - 1, 1)):  # (bit: a Thumb function's address, its low bit set)
            if exact in found and (not bit or value & 1):
                return next(iter(found[exact])) + bit if len(found[exact]) == 1 else value
        if not CAST.search(before):
            return value
        # A base whose field the code loads: every address reached from it has to have moved alike
        shifts = {new - old for old, news in found.items() if value < old < value + REACH for new in news}
        return value + next(iter(shifts)) if len(shifts) == 1 else value

    out, at = [], 0
    for token in TOKENS.finditer(source):
        number = INTEGER.fullmatch(token.group())
        if number is None:
            continue
        hexadecimal = number[1].lower().startswith('0x')
        value = int(number[1], 16 if hexadecimal else 10)
        if value < LOWEST:
            continue
        new = other(value, source[max(0, token.start() - 64):token.start()])
        if new != value and new >= 0:
            out += [source[at:token.start()], f'0x{new:08X}' if hexadecimal else str(new), number[2]]
            at = token.end()
    return ''.join([*out, source[at:]])


def between(source: str, a, b) -> str:
    """`moved` for two functions' fingerprints (twins.Print), whose addresses are listed in the same order."""
    return moved(source, zip(a.addrs, b.addrs))
