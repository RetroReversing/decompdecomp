"""Code that carries on past the end of a mapped range is found at the same address (continued_code.py)."""

import struct

from decompnet.consoles.n64 import code
from decompnet.consoles.n64.continued_code import continued

FRAME, FREE, RA_SAVE, JR_RA, NOP = 0x27BDFFE8, 0x27BD0018, 0xAFBF0014, 0x03E00008, 0
START, BASE = 0x2000, 0x80200000  # the first range: ROM offset and RAM address


def program(at: int, functions: int, address: int) -> bytes:
    """`functions` small framed functions loaded at `address`, each calling the next one."""
    size = 8 * 4
    words = []
    for i in range(functions):
        callee = address + size * ((i + 1) % functions)
        words += [FRAME, RA_SAVE, 0x0C000000 | ((callee >> 2) & 0x3FFFFFF), NOP, 0x8FBF0014, NOP, JR_RA, FREE]
    return struct.pack(f">{len(words)}I", *words)


def image(second_address: int):
    first = program(START, 200, BASE)
    end = START + len(first)
    second = program(end, 200, second_address)
    rom = bytearray(0x10000)
    rom[START:end] = first
    rom[end:end + len(second)] = second
    return bytes(rom), end, end + len(second)


def test_the_rest_of_a_program_is_found_at_its_address():
    first_size = 200 * 32
    rom, end, stop = image(BASE + first_size)

    (found,) = continued(rom, [(START, end, BASE)])

    assert found == (end, stop, BASE + first_size)


def test_code_loaded_somewhere_else_is_left_alone():
    rom, end, _ = image(0x80300000)

    assert continued(rom, [(START, end, BASE)]) == []


def test_data_after_a_range_is_left_alone():
    rom, end, _ = image(BASE + 200 * 32)
    rom = rom[:end] + bytes(len(rom) - end)

    assert continued(rom, [(START, end, BASE)]) == []


def test_an_import_joins_it_to_the_range_and_scopes_what_it_overlaps():
    rom, end, stop = image(BASE + 200 * 32)
    other = (0xE000, 0xF000, BASE + 200 * 32)  # another overlay in the RAM the rest of the program uses
    lines = []

    longer, scoped = code._join_continued(rom, [(START, end, BASE), other], [], set(), lines.append)

    assert (START, stop, BASE) in longer
    assert {START, other[0]} <= set(scoped)
    assert lines
