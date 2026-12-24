"""What a MIPS reference emulator's hits say (app/emulator_watch.py, watch_in_emulator): the calling convention and the
store instructions, read from the hit's registers. arm_debugger.py is ARM's."""
from __future__ import annotations

EXAMPLE_ADDRESS = "802A45C8"
# the emulator's messages that are no fault of the run
IGNORE_ERRORS = ("core: Unable to open rom database",)
# MIPS stores: opcode -> (bytes written, the C type the store says). A float store (swc1, sdc1) says the type; an
# integer store says its width, and the unsigned type of that width is the least it claims.
STORES = {0x28: (1, "u8"), 0x29: (2, "u16"), 0x2B: (4, "u32"), 0x3F: (8, "u64"), 0x39: (4, "f32"), 0x3D: (8, "f64")}


def call_text(symbols, hit) -> str:
    words = " ".join(f"{w:08X}" for w in hit.words)
    return (f"called from {symbols.label(hit.ra - 8)} (returns to {hit.ra:08X}); a0-a3 "
            + " ".join(f"{a:08X}" for a in hit.args) + f"; words at a0: {words}")


def write_text(symbols, hit) -> str:
    return (f"written by {symbols.label(hit.pc)} (pc {hit.pc:08X}), $ra {symbols.label(hit.ra)}; "
            f"a0 {hit.args[0]:08X} a1 {hit.args[1]:08X} v0 {hit.v0:08X}")


def store_type(read, hit, big_endian: bool) -> tuple[int, str] | None:
    """(bytes, C type) the store at the hit's pc writes; None when it is no store or its code can't be read."""
    raw = read(hit.pc, 4)
    if raw is None or len(raw) < 4:
        return None
    return STORES.get(int.from_bytes(raw, "big" if big_endian else "little") >> 26)
