"""A code range placed at the wrong address, shown by its absolute jumps.

A compiler's `j` stays inside its own function, so it names an address in the range that holds it, while branches
and `jal` read the same wherever the range is placed. Top Gear Rally 2's main program continues in seven ranges
that were given the boot code's address: all their `j` words pointed outside them, so the 23 functions holding one
could not match at any spelling."""


def _jumps(image, lo, hi, vram):
    """The target of every `j` in image[lo:hi], placed at `vram`."""
    for pos in range(lo, hi - 3, 4):
        word = int.from_bytes(image[pos:pos + 4], 'big')
        if word >> 26 == 2:
            yield (vram + pos - lo + 4) & 0xF0000000 | (word & 0x3FFFFFF) << 2


def proven(image, found, taken=(), log=print):
    """(`found` with each range moved to the one address another range's mapping gives it, when none of its `j`
    words stays inside it where it is and all of them do there; the ROM starts moved). A moved range may share RAM
    with another of `found` (an overlay: the caller scopes it), never with `taken`."""
    result = list(found)
    mappings = {vram - lo for lo, _, vram in (*taken, *result)}
    moved = set()
    for i, (lo, hi, vram) in enumerate(result):
        now = list(_jumps(image, lo, hi, vram))
        if len(now) < 2 or any(vram <= t < vram + hi - lo for t in now):
            continue
        fits = []
        for mapping in mappings:
            base = lo + mapping
            end = base + hi - lo
            if (mapping != vram - lo and 0x80000400 <= base and end <= 0x80800000
                    and all(base <= t < end for t in _jumps(image, lo, hi, base))
                    and not any(v < end and base < v + b - a for a, b, v in taken)):
                fits.append(base)
        if len(fits) == 1:
            result[i] = lo, hi, fits[0]
            moved.add(lo)
    if moved:
        log(f'Moved {len(moved)} code range{"" if len(moved) == 1 else "s"} to the address their absolute jumps name.')
    return result, moved
