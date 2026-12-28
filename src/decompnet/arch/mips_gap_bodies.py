"""Functions nobody calls, in the bytes between two functions that are already known.

A C++ game's getters, setters and thunks are reached through vtables, through another overlay, or not at all, so a
search that starts from calls never lists them: a racing game's project had 260 of them, some of only two
instructions, between functions it did list. One closed body in arbitrary bytes proves little. Here the whole gap has
to be accounted for: it starts where a known function ends, every body starts where the one before it ended (or after
alignment), and the last one reaches the next known function."""

from __future__ import annotations

from .mips import JR_RA, _mips_uses, is_frame, rabbitizer_category
from .mips_code_recovery import MAX_BYTES, called_extent, leaf_extent

_BRANCHES = {1, 4, 5, 6, 7, 20, 21, 22, 23}
_ENTRY_REGISTERS = {0, 4, 5, 6, 7, 25, 28, 29, 31}  # what a caller sets: arguments, the call register, gp, sp, ra
_SAVED = {*range(16, 24), 30}


def _transfers(word):
    op = word >> 26
    return op in _BRANCHES or op in (2, 3) or op == 0 and word & 63 in (8, 9) or op == 17 and (word >> 21) & 31 == 8


def reads_unset_register(image, start, end, *, big_endian=True, cpu=''):
    """Whether the straight run at `start` uses a register no caller sets, before setting it: leftover bytes that
    happen to decode (`ll $v1, 0x3FBE($s2)` in front of a constructor), not a function's first instruction."""
    order = 'big' if big_endian else 'little'
    known = set(_ENTRY_REGISTERS)
    delay = False
    for at in range(start, end-3, 4):
        word = int.from_bytes(image[at:at+4], order)
        uses = _mips_uses(word, cpu)
        if uses is None:
            return word >> 26 in (0x30, 0x34, 0x38, 0x3c)  # ll, lld, sc, scd: no compiler opens a function with one
        op, base, value = word >> 26, (word >> 21) & 31, (word >> 16) & 31
        spilled = {value} if op in (0x2b, 0x3f) and base == 29 and value in _SAVED else set()
        if uses[0] - known - spilled or uses[1] == {0} and word and not _transfers(word):
            return True  # (or it computes into $zero: small numbers read as shifts)
        if delay:
            return False
        known |= uses[1]
        delay = _transfers(word)
    return False


def single_return_extent(image, start, end, vram, *, big_endian=True, cpu=''):
    """A framed body around a switch whose table nobody could read: one frame, popped by its first return, with an
    indirect jump inside and every direct branch landing in the body. A second function could only follow that return,
    so the caller has to show that the next one starts right after it."""
    import rabbitizer

    order = 'big' if big_endian else 'little'
    end = min(end, start+MAX_BYTES)
    word = lambda at: int.from_bytes(image[at:at+4], order)
    amount, targets, indirect = None, set(), False
    for at in range(start, end-7, 4):
        w = word(at)
        op = w >> 26
        if not rabbitizer.Instruction(w, 0, rabbitizer_category(cpu)).isValid():
            return None
        if is_frame(w):
            if amount is not None or at-start > 64:
                return None
            amount = 0x10000-(w & 0xffff)
        elif not _transfers(w):
            continue
        elif amount is None:
            return None
        elif w == JR_RA:
            pop = 0x27bd0000 | amount
            size = at+8-start
            if not indirect or pop not in (word(at-4), word(at+4)) or any(
                    not start <= target < start+size for target in targets):
                return None
            return size
        elif op == 0 and w & 63 == 8:
            indirect = True
        elif op == 2:
            targets.add(start + (((vram+at+4-start) & 0xf0000000) | (w & 0x3ffffff) << 2) - vram)
        elif op not in (0, 3):
            targets.add(at+4+(((w & 0xffff) ^ 0x8000)-0x8000)*4)
    return None


def bodies(image, start, end, vram, *, entries=(), big_endian=True, cpu='', table_ranges=(), check=lambda: None):
    """Yield the (start, end, vram) of each function from `start` on, one after another, up to `end`; then None if
    something in between is neither a complete function nor alignment. `entries`: addresses something calls or points
    at, which no body may hold inside."""
    options = dict(big_endian=big_endian, cpu=cpu)
    entries = sorted(address for address in entries if vram <= address < vram+end-start)

    def size_at(at):
        address = vram+at-start
        if reads_unset_register(image, at, end, **options):
            return None
        size = (leaf_extent(image, at, end, address, table_ranges=table_ranges, **options)
                or called_extent(image, at, end, address, table_ranges=table_ranges, max_lead=16, global_store_lead=True,
                                 allow_load_delay=True, allow_scheduled_stores=True, **options)
                or single_return_extent(image, at, end, address, **options))
        return None if not size or any(address < entry < address+size for entry in entries) else size

    at = start
    while at < end:
        check()
        address = vram+at-start
        if not any(image[at:at+4]):
            at += 4
        elif size := size_at(at):
            yield at, at+size, address
            at += size
        else:
            # A source file's code ends on 16 bytes, and some assemblers fill the rest with whatever was in memory.
            skip = -address % 16
            if not skip or at+skip > end or any(address <= entry < address+skip for entry in entries):
                yield None
                return
            at += skip


def between(image, start, end, vram, **options):
    """The functions that fill image[start:end], or [] when any of it stays unexplained."""
    found = list(bodies(image, start, end, vram, **options))
    return [] if None in found else found
