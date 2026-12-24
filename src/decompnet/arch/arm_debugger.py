"""What an ARM reference emulator's hits say (app/emulator_watch.py, watch_in_emulator): the calling convention (r0-r3,
lr with the Thumb bit), ARM and Thumb stores, DMA and BIOS writes. mips_debugger.py is MIPS's."""
from __future__ import annotations

EXAMPLE_ADDRESS = "03001234"
IGNORE_ERRORS: tuple[str, ...] = ()


def _call_site(lr: int) -> int:
    """The call that returns to `lr`: a BL, 4 bytes in both ARM and Thumb (bit 0 of lr says the caller is Thumb)."""
    return (lr & ~1) - 4


def call_text(symbols, hit) -> str:
    words = " ".join(f"{w:08X}" for w in hit.words)
    return (f"called from {symbols.label(_call_site(hit.ra))} (returns to {hit.ra & ~1:08X}, "
            f"{'Thumb' if hit.ra & 1 else 'ARM'} caller); r0-r3 " + " ".join(f"{a:08X}" for a in hit.args)
            + f"; words at r0: {words}")


def write_text(symbols, hit) -> str:
    where = f"{symbols.label(hit.pc)} (pc {hit.pc:08X}, {'Thumb' if hit.thumb else 'ARM'})"
    if hit.via == "dma":
        where = f"a DMA transfer started around {where}"
    elif hit.via == "bios":
        where = f"a BIOS routine (SWI) called by {where}"
    return (f"written by {where}, lr {symbols.label(hit.ra & ~1)}; r0 {hit.args[0]:08X} r1 {hit.args[1]:08X} "
            f"value {hit.value:08X}")


def store_type(read, hit, big_endian: bool) -> tuple[int, str] | None:
    """(bytes, C type) the CPU store at the hit's pc writes; None for DMA and BIOS writes, a multiple store (its
    registers say nothing of one variable's type) or code that can't be read."""
    if hit.via != "cpu":
        return None
    size = 2 if hit.thumb else 4
    raw = read(hit.pc, size)
    if raw is None or len(raw) < size:
        return None
    word = int.from_bytes(raw, "little")
    widths = {1: (1, "u8"), 2: (2, "u16"), 4: (4, "u32")}
    if hit.thumb:
        top, group = word >> 11, word >> 9
        width = {0b01100: 4, 0b01110: 1, 0b10000: 2, 0b10010: 4}.get(top) or \
            {0b0101000: 4, 0b0101001: 2, 0b0101010: 1}.get(group)
    elif (word >> 26) & 3 == 1 and not (word >> 20) & 1:  # str, strb
        width = 1 if (word >> 22) & 1 else 4
    elif (word >> 25) & 7 == 0 and word & 0xF0 == 0xB0 and not (word >> 20) & 1:  # strh
        width = 2
    else:
        width = None
    return widths.get(width)
