"""Compare a project's inputs without minding what things are called, or what can't affect the check.

A check that takes minutes (moving a function's start, rechecking a suggested match) refuses to save when its inputs
changed meanwhile. Compared whole, the symbol table, the headers and every matched function's C changed with each
rename, so while agents polished an N64 game (a rename every 30-60 s) three start changes were refused for good and
had to wait for the polishing to be stopped. A rename moves no bytes: read names as the addresses they stand for,
and compare only the symbols the checked code can reach.
"""
import bisect
import json
import re
from functools import lru_cache

_WORD = re.compile(r'\b[A-Za-z_]\w*')
_AUTO = re.compile(r'(?:func|D)_([0-9A-Fa-f]{8})')


@lru_cache(maxsize=64)
def _addresses(symbols: tuple) -> dict:
    return {name: f'@{address:08X}' for name, address, *_ in symbols}


@lru_cache(maxsize=256)
def text(value: str, symbols: tuple) -> str:
    """`value` (C or a header) with every symbol's name, and every func_/D_ address name, replaced by its address.
    `symbols`: (name, address, ...) tuples. Comments too, as a rename rewrites them."""
    names = _addresses(symbols)

    def address(match):
        word = match[0]
        if word in names:
            return names[word]
        auto = _AUTO.fullmatch(word)
        return f'@{auto[1].upper()}' if auto else word

    return _WORD.sub(address, value or '')


def reached(symbols: tuple, fn) -> list:
    """The (name, address, size, kind) symbols a match of `fn` can link to: those its relocations point into and
    those inside its own extent, names kept, since its C must use the current ones."""
    try:
        refs = sorted({int(reloc[2]) for reloc in json.loads(fn['relocs'] or '[]')})
    except (TypeError, ValueError, IndexError):
        return list(symbols)  # an unfamiliar relocation format: compare everything
    lo = fn['vram']
    hi = lo + max(fn['size'] or 0, 1) if lo is not None else None

    def used(row):
        _, address, size, _ = row
        at = bisect.bisect_left(refs, address)
        return (at < len(refs) and refs[at] < address + max(size or 0, 1)) or (lo is not None and lo <= address < hi)

    return [row for row in symbols if used(row)]
