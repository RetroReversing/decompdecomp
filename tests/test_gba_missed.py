"""The functions luvdis leaves out of a GBA split or cuts short (consoles/gba/missed.py), in homemade code. Each case is
one an audit of eleven imported games found many times."""
import struct

from decompnet.arch import arm_flow
from decompnet.consoles.gba import missed
from decompnet.consoles.gba import split as gba_split

BASE = 0x08000000


def rom(parts: dict[int, bytes], size: int = 0x4000) -> bytes:
    data = bytearray(b"\0" * size)
    for at, code in parts.items():
        data[at:at + len(code)] = code
    return bytes(data)


def half(*words: int) -> bytes:
    return struct.pack(f"<{len(words)}H", *words)


def word(*words: int) -> bytes:
    return struct.pack(f"<{len(words)}I", *words)


def bl(at: int, target: int) -> bytes:
    offset = target - at - 4
    return half(0xF000 | offset >> 12 & 0x7FF, 0xF800 | offset >> 1 & 0x7FF)


PUSH, POP, NOP, BX_LR = 0xB500, 0xBD00, 0x46C0, 0x4770


def added(image, *listed):
    return {a - BASE: (size, thumb) for a, size, thumb, _ in missed.complete(image, [
        (BASE + at, size, thumb) for at, size, thumb in listed])[2]}


def caller(at: int, target: int) -> bytes:
    return half(PUSH) + bl(at + 2, target) + half(POP)


def test_a_called_function_with_a_pool_in_its_middle_and_one_after_a_pool_are_found():
    # ldr r0, [pc, #4]; b past the pool; the pool; ldr r0, [r0]; pop: straight ahead the pool reads as code
    middle = half(PUSH, 0x4801, 0xE002, NOP) + word(0xFFFFFFFF) + half(0x6800, POP)
    leaf = half(0x4800, BX_LR) + word(0x03001234)  # ldr r0, [pc]; bx lr; its pool
    image = rom({0x200: caller(0x200, 0x210), 0x210: middle, 0x220: leaf, 0x228: half(0x2001, BX_LR)})
    found = added(image, (0x200, 8, True))
    assert found[0x210] == (16, True) and found[0x220] == (8, True) and found[0x228] == (4, True)


def test_a_long_jump_written_as_bl_stays_inside_its_function():
    body = bytearray(half(NOP) * 0x500)
    body[0:4] = half(PUSH, 0x2800)  # push {lr}; cmp r0, #0
    body[4:6] = half(0xD001)  # beq over the jump
    body[6:10] = bl(0x216, 0x210 + 0x900)
    body[0xA00 - 2:0xA00] = half(POP)
    image = rom({0x200: caller(0x200, 0x210), 0x210: bytes(body)})
    assert added(image, (0x200, 8, True))[0x210] == (0xA00, True)
    flow = arm_flow.read(bytes(body), BASE + 0x210, True)
    assert not flow.reached[BASE + 0x216].call and flow.reached[BASE + 0x216].ends
    # a `bl` to a function with a frame of its own stays a call
    body[0x900:0x902] = half(PUSH)
    assert arm_flow.read(bytes(body), BASE + 0x210, True).reached[BASE + 0x216].call


def test_a_switch_whose_table_is_with_the_read_only_data():
    # cmp r0, #1; bhi; lsls r0, #2; ldr r1, =table; adds r0, r0, r1; ldr r0, [r0]; mov pc, r0; pool; two cases; pop
    code = half(PUSH, 0x2801, 0xD809, 0x0080, 0x4901, 0x1840, 0x6800, 0x4687) + word(BASE + 0x3000) \
        + half(0x2001, 0xE000, 0x2002, POP)
    table = word(BASE + 0x224, BASE + 0x228)
    image = rom({0x200: caller(0x200, 0x210), 0x210: code, 0x3000: table})
    assert added(image, (0x200, 8, True))[0x210] == (len(code), True)
    fn = gba_split.discovered_function(image, 0x210, len(code), "f", "rom", True)
    assert ".byte" not in fn.asm and (16, 2, BASE + 0x3000) in fn.refs


def test_stubs_and_arm_routines_that_are_called_are_functions():
    image = rom({0x200: half(PUSH) + bl(0x202, 0x210) + bl(0x206, 0x214) + half(POP, 0),
                 0x210: half(0x4718, NOP),  # _call_via_r3
                 0x214 + 0: half(0x4778, NOP) + word(0xEA000000),  # bx pc; nop; b 0x220 (ARM)
                 0x220: word(0xE0800001, 0xE12FFF1E)})
    found = added(image, (0x200, 12, True))
    assert found[0x210] == (4, True) and found[0x214] == (8, True) and found[0x220] == (8, False)


def test_the_entry_point_is_listed():
    crt0 = word(0xE3A00012, 0xE129F000, 0xEAFFFFFC)  # mov r0, #0x12; msr cpsr_fc, r0; b back to the start
    image = rom({0: word(0xEA00002E), 0xC0: crt0, 0x200: half(0x2001, BX_LR)})
    assert added(image, (0x200, 4, True))[0xC0] == (12, False)
    out = gba_split._completed(image, [gba_split.GbaFunction("f", BASE + 0x200, 0x200, image[0x200:0x204], "", 2)],
                               lambda *_: None)
    assert [(f.vram - BASE, f.asm_only) for f in out] == [(0xC0, True), (0x200, False)]  # no C makes it


def test_a_function_cut_short_is_completed_and_a_start_in_its_pool_is_none():
    # beq to an epilogue after the pool: the listing stopped before it, at a "function" that is a pool word
    code = half(PUSH, 0x4801, 0xD003, 0xE002) + word(0x0300B5F0) + half(NOP, NOP, POP)
    image = rom({0x200: code, 0x240: half(PUSH, 0x2000, POP)})
    false, grown, _ = missed.complete(image, [(BASE + 0x200, 8, True), (BASE + 0x208, 2, True), (BASE + 0x240, 6, True)])
    assert false == {BASE + 0x208} and grown == {BASE + 0x200: len(code)}
    false, grown, _ = missed.complete(image, [(BASE + 0x200, 8, True), (BASE + 0x240, 6, True)])
    assert not false and grown == {BASE + 0x200: len(code)}


def test_a_function_cut_in_the_middle_of_a_call_is_completed():
    # A real game's list of calls ended after the first halfword of its last `bl`: no branch or load named the rest.
    whole = half(0xB500) + bl(0x202, 0x300) + bl(0x206, 0x320) + half(0xBC01, 0x4700)
    image = rom({0x200: whole, 0x300: half(0x4770), 0x320: half(0x4770)})
    others = [(BASE + 0x300, 2, True), (BASE + 0x320, 2, True)]
    assert missed.complete(image, [(BASE + 0x200, 8, True), *others])[1] == {BASE + 0x200: len(whole)}
    assert missed.complete(image, [(BASE + 0x200, len(whole), True), *others])[1] == {}


def test_a_table_word_needs_a_frame_and_data_far_from_the_code_is_never_searched():
    framed, leaf = half(0xB510, 0x2001, 0xBC10, 0xBC01, 0x4700), half(0x2001, BX_LR)
    image = rom({0x200: half(0x2001, BX_LR), 0x20000: word(BASE + 0x30001, BASE + 0x30101),
                 0x30000: framed, 0x30100: leaf, 0x38000: framed}, 0x40000)
    assert added(image, (0x200, 4, True)).keys() == {0x30000}


def test_the_split_ends_with_whole_functions_that_do_not_overlap(tmp_path, monkeypatch):
    leaf = half(0x4800, BX_LR) + word(0x03001234)
    image = rom({0x200: caller(0x200, 0x210), 0x210: leaf, 0x218: leaf, 0x220: half(0x4718, NOP), 0x224: half(0x4718, NOP)})
    game = tmp_path / "game.gba"
    game.write_bytes(image)
    monkeypatch.setattr(gba_split, "find_functions", lambda *a, **k: ("", [BASE + 0x200]))
    out = gba_split.split(game, tmp_path, log=lambda *_: None)
    assert [f.vram - BASE for f in out][:3] == [0x200, 0x210, 0x218]
    assert all(a.vram + a.size <= b.vram for a, b in zip(out, out[1:]))
    assert len({f.name for f in out}) == len(out) and all(image[f.rom:f.rom + f.size] == f.code for f in out)
