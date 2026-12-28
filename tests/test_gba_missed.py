"""The functions luvdis leaves out of a GBA split or cuts short (consoles/gba/missed.py), in homemade code. Each case is
one an audit of eleven imported games found many times."""
import struct

from decompnet.arch import arm_flow
from decompnet.consoles.gba import GBA, missed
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


def test_a_switch_in_the_programs_second_copy_still_holds_the_first_ones_addresses():
    # The cartridge holds the program twice, byte for byte: the cases of the second copy's switch were functions of
    # their own, since its table names the first copy's.
    code = half(PUSH, 0x2801, 0xD80B, 0x0080, 0x4901, 0x1840, 0x6800, 0x4687) + word(BASE + 0x224, BASE + 0x22C, BASE + 0x230) \
        + half(0x2001, 0xE000, 0x2002, POP)
    part = caller(0x200, 0x210) + half(0) * 4 + code
    image = rom({0x200: part, 0x2200: part}, 0x8000)
    # (as luvdis lists the copy: up to the table, then the case after it)
    false, sizes, found = missed.complete(image, [(BASE + 0x2200, 8, True), (BASE + 0x2210, 0x1C, True), (BASE + 0x222C, 4, True)])
    assert false == {BASE + 0x222C} and sizes[BASE + 0x2210] == len(code) and not found
    flow = arm_flow.read(code, BASE + 0x2210, True, image=image, base=BASE)
    assert not flow.unresolved and flow.tables == {BASE + 0x2224: [BASE + 0x222C, BASE + 0x2230]}
    asm = gba_split.discovered_function(image, 0x2210, len(code), "f", "rom", True).asm
    assert ".byte" not in asm and "_08002220: .4byte _08002224" in asm and "\t.4byte _0800222C" in asm
    # the same words with other code where they point prove nothing
    image = rom({0x2200: part}, 0x8000)
    assert arm_flow.read(code, BASE + 0x2210, True, image=image, base=BASE).unresolved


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


def test_a_listing_that_runs_over_other_functions_is_split_up():
    # luvdis lists hand-written code as one function: three share the pool behind the last, which one loads its word of
    first = half(0x4803, 0x6800, BX_LR)  # ldr r0, [pc, #12]; ldr r0, [r0]; bx lr
    second = half(0x1C20, BX_LR)  # adds r0, r4, #0; bx lr: takes its argument in r4
    third = half(0x2003, BX_LR)
    code = first + second + third + half(0) + word(0x03001234)
    image = rom({0x200: code, 0x240: half(PUSH, 0x2000, POP)})
    first_pool = arm_flow.read(code, BASE + 0x200, True).reached[BASE + 0x200].literal
    assert first_pool == BASE + 0x210
    false, sizes, found = missed.complete(image, [(BASE + 0x200, len(code), True), (BASE + 0x240, 6, True)])
    assert not false and sizes[BASE + 0x200] == 6
    assert {(a - BASE, size) for a, size, _, _ in found} >= {(0x206, 4), (0x20A, 4)}
    # the unreached end of a function (an epilogue a compiler left) is no function: it pops what nobody pushed there
    dead = half(PUSH, 0xE7FE, 0xBC01, 0x4700)  # push {lr}; b itself; pop {r0}; bx r0
    false, sizes, found = missed.complete(rom({0x200: dead}), [(BASE + 0x200, 8, True)])
    assert not false and not sizes and not found


def test_an_empty_function_behind_a_listed_ones_pool_is_split_off():
    code = half(0x4800, BX_LR) + word(0x03001234) + half(BX_LR)  # ldr r0, [pc, #0]; bx lr; pool; bx lr
    _, sizes, found = missed.complete(rom({0x200: code}), [(BASE + 0x200, len(code), True)])
    assert sizes == {BASE + 0x200: 8} and [(a - BASE, size) for a, size, *_ in found] == [(0x208, 2)]


def test_framed_functions_in_one_listing_are_split_off_before_bytes_nothing_explains():
    framed = half(0xB510, 0x2401, 0x1C20, 0xBC10, 0xBC02, 0x4708)  # push {r4, lr}; ..; pop {r4}; pop {r1}; bx r1
    junk = half(0xFD00, 0xEA00) + half(0) * 40 + half(0xFEFE, 0xEAFF)
    code = framed * 3 + junk
    _, sizes, found = missed.complete(rom({0x200: code}), [(BASE + 0x200, len(code), True)])
    assert sizes == {BASE + 0x200: 12} and [(a - BASE, size) for a, size, *_ in found] == [(0x20C, 12), (0x218, 12)]
    # without frames the rest may as well be data that reads as code
    leaves = half(0x2003, BX_LR) * 3 + junk
    assert missed.complete(rom({0x200: leaves}), [(BASE + 0x200, len(leaves), True)])[1:] == ({}, [])


def test_a_listing_that_stops_inside_the_function_glued_behind_it():
    # a leaf listed up to its second instruction, with a known function behind it
    first = half(PUSH, 0x2001, 0xBC01, 0x4700)  # push {lr}; movs r0, #1; pop {r0}; bx r0
    leaf = half(0x3028, 0x2104, 0x7802, 0x4311, 0x7001, BX_LR)
    image = rom({0x200: first + leaf, 0x214: half(PUSH, 0x2000, POP)})
    _, sizes, found = missed.complete(image, [(BASE + 0x200, 12, True), (BASE + 0x214, 6, True)])
    assert sizes == {BASE + 0x200: 8} and [(a - BASE, size) for a, size, *_ in found] == [(0x208, 12)]


def test_a_cut_leaves_the_alignment_behind_each_part_in_neither():
    first, second = half(0x2001, 0x2002, BX_LR, 0), half(0x2003, 0x2004, BX_LR, 0)
    row = {"name": "f", "vram": BASE + 0x200, "rom_offset": 0x200, "target": first + second, "meta": '{"thumb": true}',
           "relocs": "[]", "asm": gba_split.thumb_asm(first + second, BASE + 0x200, "f", [BASE + 0x208])}
    head, tail = gba_split.split_function(row, BASE + 0x208, "g")
    assert (head.size, tail.vram, tail.size) == (6, BASE + 0x208, 6)
    assert "0x00" not in head.asm + tail.asm and "movs r0, r0" not in head.asm + tail.asm
    # a zero word its code loads is its pool
    pool = half(0x4800, BX_LR) + word(0)
    row.update(target=pool + second, asm=gba_split.thumb_asm(pool + second, BASE + 0x200, "f", [BASE + 0x208]))
    assert gba_split.split_function(row, BASE + 0x208, "g")[0].size == 8


def test_a_function_cut_inside_a_call_gets_its_real_end():
    code = half(PUSH) + bl(0x202, 0x240) + half(POP)
    image = rom({0x200: code, 0x240: half(PUSH, POP)})
    assert missed.complete(image, [(BASE + 0x200, 4, True), (BASE + 0x240, 4, True)])[1] == {BASE + 0x200: 8}


def test_code_behind_a_call_through_ip_and_far_jumps_are_read():
    # push; ldr r0, =ram; mov ip, pc; bx r0: a routine in fast RAM that comes back through ip
    call = half(PUSH, 0x4802, 0x46FC, 0x4700, 0x2001, POP) + word(0x03000001)
    assert missed.entry_at(rom({0x200: call}), BASE + 0x200, BASE + 0x300) == (BASE + 0x210, True)
    veneer = half(0x4C00, 0x4720) + word(BASE + 0x301)  # ldr r4, [pc]; bx r4
    image = rom({0x200: half(PUSH, POP), 0x204: veneer, 0x300: half(PUSH, POP)})
    found = added(image, (0x200, 4, True))
    assert found[0x204] == (8, True) and found[0x300] == (4, True)


def test_hand_written_arm_code_is_whole_and_no_c():
    mixer = word(0xE92D0FF0, 0xE1A08004, 0xE8BD0FF0, 0xE1A0000E, 0xE12FFF10)  # push r4-r11, no lr; bx r0
    main = half(PUSH, 0x4801, POP, 0) + word(BASE + 0x220) * 2
    image = rom({0x200: main, 0x220: mixer})
    assert added(image, (0x200, 0x10, True))[0x220] == (20, False)
    # words behind its last instruction that it takes the address of are its own
    own = word(0xE28F0004, 0xE5901000, 0xE12FFF1E, 7, 8)  # add r0, pc, #4; ldr r1, [r0]; bx lr
    assert missed.entry_at(rom({0x200: own}), BASE + 0x200, BASE + 0x214) == (BASE + 0x214, False)
    # a jump to an address it works out: whole up to the next function
    code = word(0xE92D4010, 0xE3A04000, *[0xE2844001] * 6, 0xE08FF004, 0xE1A00000, 0xE8BD8010)
    end = BASE + 0x200 + len(code)
    assert missed.entry_at(rom({0x200: code}), BASE + 0x200, end) == (end, False)
    # one that reads a register its caller set has no C, and no agbcc_arm range
    uses = word(0xE1A00004, 0xE12FFF1E)  # mov r0, r4; bx lr
    fn = gba_split.discovered_function(rom({0x200: uses}), 0x200, 8, "f", "rom", False)
    assert fn.asm_only and not GBA.initial_compiler_ranges([fn], {"toolchain": "agbcc", "flags": ["-O2"]})


def test_text_a_function_loads_is_no_function():
    main = half(PUSH, 0x4801, POP, 0) + word(BASE + 0x401) * 2
    image = rom({0x200: main, 0x400: b"\x00Hello  pG" + bytes(6)})  # reads as a few instructions and a return
    assert not added(image, (0x200, 0x10, True))


def test_a_start_in_the_middle_of_a_table_of_addresses_is_none():
    image = rom({0x200: half(PUSH, POP), 0x240: word(BASE + 0xBD94, BASE + 0xBD98, BASE + 0xBD9C)}, 0x10000)
    false, _, _ = missed.complete(image, [(BASE + 0x200, 4, True), (BASE + 0x242, 4, True), (BASE + 0x246, 4, True)])
    assert false == {BASE + 0x242, BASE + 0x246}  # lsrs r0, r0, #32; pop {.., pc}


def test_text_and_alignment_are_no_functions_and_a_reset_ends_one():
    reset = half(0x4802, 0x4685, 0xDF01, 0xDF00) + word(0xFFFFFFFF, 0xFFFFFFFF, 0x03007F00)  # ldr r0; mov sp, r0; svc #1; svc #0
    image = rom({0x200: half(PUSH) + bl(0x202, 0x210) + half(POP), 0x210: reset, 0x400: b"\0DESTROY THEM\0\0"})
    false, _, found = missed.complete(image, [(BASE + 0x200, 8, True), (BASE + 0x208, 2, True), (BASE + 0x400, 14, True)])
    assert false == {BASE + 0x208, BASE + 0x400}
    assert (BASE + 0x210, 8, True, "known code calls it") in found
    assert missed.unlisted(image, [(BASE + 0x200, BASE + 0x208, True), (BASE + 0x400, BASE + 0x40E, True)])["data"] == {BASE + 0x400}


def test_a_call_far_ahead_whose_result_is_used_is_no_jump():
    body = bytearray(half(NOP) * 0x500)
    body[0:2] = half(PUSH)
    body[2:6] = bl(0x212, 0x210 + 0x900)  # a leaf that saves nothing, 2 KB on, in a stretch nobody has listed yet
    body[6:0xA] = half(0x1C04, POP)  # adds r4, r0, #0: what the call gave back
    body[0x900:0x904] = half(0x2001, BX_LR)
    image = rom({0x200: caller(0x200, 0x210), 0x210: bytes(body)})
    found = added(image, (0x200, 8, True))
    assert found[0x210] == (0xA, True) and found[0xB10] == (4, True)


def test_data_behind_a_long_jump_does_not_hide_the_code_after_it():
    # push; cmp; beq to 0x208; b to 0x20A; 0x208: ldr r1, =the word at 0x210; 0x20A: beq to 0x214; bl to 0xAF0 (GCC's
    # jump past 2 KiB). The word reads as `ldr r1, [pc, #4]`: taken for code before the load that proves it data is
    # read, it makes a pool word of the instructions at 0x218
    code = bytearray(half(NOP) * 0x480)
    code[0:0xC] = half(PUSH, 0x2800, 0xD000, 0xE000, 0x4901, 0xD003)
    code[0xC:0x10] = bl(0x20C, 0x200 + 0x8F0)
    code[0x10:0x14] = word(0x46C04901)
    code[0x8F0:0x8F4] = half(0x2001, POP)
    code = bytes(code[:0x8F4])
    flow = arm_flow.read(code, BASE + 0x200, True)
    assert flow.pool == {BASE + 0x210} and flow.reached[BASE + 0x20C].ends
    assert missed.entry_at(rom({0x200: code}), BASE + 0x200, BASE + 0x1000) == (BASE + 0x200 + 0x8F4, True)


def test_a_start_two_bytes_early_in_the_pool_before_it_is_moved():
    first = half(PUSH, 0x4801, POP, 0) + word(0x0804BD10)  # its pool word's upper half reads as an instruction
    image = rom({0x200: first, 0x20C: first, 0x218: half(PUSH, 0x2001, POP, 0)})
    false, _, found = missed.complete(image, [(BASE + 0x200, 10, True), (BASE + 0x20A, 12, True), (BASE + 0x216, 8, True)])
    assert false == {BASE + 0x20A, BASE + 0x216}
    assert {(BASE + 0x20C, 12, True), (BASE + 0x218, 6, True)} <= {f[:3] for f in found}


def test_a_second_entry_into_a_function_is_kept_when_code_found_later_calls_it():
    # cmp r0, #1; beq to 0x208; adds; 0x208: a tail of `n` more bytes
    def listing(n):
        image = rom({0x200: half(PUSH, 0x2801, 0xD000, 0x3001) + half(*[0x3002] * (n // 2), POP), 0x240: caller(0x240, 0x208)})
        return missed.complete(image, [(BASE + 0x200, 8, True), (BASE + 0x208, n + 2, True)])
    false, _, found = listing(0x22)
    assert BASE + 0x240 in {f[0] for f in found} and not false
    assert listing(6)[0] == {BASE + 0x208}  # a short return that functions share is part of the first


def test_a_function_that_opens_with_the_high_registers_is_no_text():
    body = half(0x4640, 0x4649, 0x4652, 0x465B, PUSH, 0x2001, POP)  # mov r0, r8; mov r1, sb; mov r2, sl; mov r3, fp
    assert not missed._no_code(rom({0x202: body}), BASE + 0x202, len(body))


def test_the_alignment_after_a_function_is_no_wrong_end():
    image = rom({0x200: half(0x4700, 0x46C0, 0x4708, 0x46C0)})  # bx r0; nop; bx r1; nop
    assert missed.unlisted(image, [(BASE + 0x200, BASE + 0x202, True), (BASE + 0x204, BASE + 0x206, True)])["ends"] == {}


def test_a_piece_of_a_split_listing_that_is_completed_is_no_wrong_end(monkeypatch):
    # A real game's piece was read again once it was listed: its new size was given as a listed function's end.
    first, second = half(PUSH, 0x2001, POP, 0), half(PUSH, 0x2002, POP, 0)
    image = rom({0x200: first + second})
    split_up = missed._Search.split_up

    def short(self):  # the piece is listed two bytes short, before its return
        out = split_up(self)
        end, mode = self.spans[BASE + 0x208]
        self.spans[BASE + 0x208] = (end - 2, mode)
        return out
    monkeypatch.setattr(missed._Search, "split_up", short)
    result = missed.unlisted(image, [(BASE + 0x200, BASE + 0x210, True)])
    assert [(f["vram"], f["size"]) for f in result["found"]] == [(BASE + 0x208, 6)]
    assert set(result["ends"]) == {BASE + 0x200}


def test_a_piece_of_a_split_listing_that_is_no_function_after_all_stops_neither_import_nor_report(monkeypatch):
    # A real game's piece was then found to be in the middle of the function before it: it is in no list of starts.
    from decompnet.consoles.gba import split

    first, second = half(PUSH, 0x2001, POP, 0), half(PUSH, 0x2002, POP, 0)
    image = rom({0x200: first + second})
    false_starts = missed._Search.false_starts
    monkeypatch.setattr(missed._Search, "false_starts", lambda self: false_starts(self) | {BASE + 0x208})
    false, grown, found = missed.complete(image, [(BASE + 0x200, 0x10, True)])
    assert not false and not grown and BASE + 0x208 not in {f[0] for f in found}  # not listed again either
    assert missed.unlisted(image, [(BASE + 0x200, BASE + 0x210, True)])["inside"] == set()
    listed = split._completed(image, [split.discovered_function(image, 0x200, 0x10, "both", "rom", True)], print)
    assert [f.size for f in listed if f.name == "both"] == [0x10]


def test_a_function_after_words_of_somebody_elses_pool_is_found():
    # A game's ARM library stood behind its interrupt code, whose pool also held the startup code's words.
    other = half(0x4804, 0x4905, 0x4A05, 0x4B06, BX_LR, 0)  # ldr r0-r3 from 0x214-0x220
    first = word(0xE59F0010, 0xE12FFF1E)  # ldr r0, [0x224]; bx lr
    arm = [word(0xE92D0010, 0xE5904000, 0xE0844001 + n, 0xE8BD0010, 0xE12FFF1E) for n in (0, 1)]
    image = rom({0x200: other, 0x20C: first, 0x214: word(0x1111, 0x2222, 0x3333, 0x4444, 0x5555), 0x228: arm[0] + arm[1]})
    found = added(image, (0x200, 10, True), (0x20C, 8, False))
    assert found.get(0x228) == (20, False) and found.get(0x23C) == (20, False)


def test_arm_code_in_the_middle_of_a_thumb_function_is_none_of_its_own():
    # A sound engine's: push, adr r3, #0; bx r3 into ARM, and add r3, pc, #4; add r3, r3, #1; bx r3 back out.
    body = half(PUSH, 0x1C1E, 0xA300, 0x4718) + word(0xE3A04000, 0xE2844001, 0xE28F3004, 0xE2833001, 0xE12FFF13) \
        + half(0xBC30, 0xBC01, 0x4700, 0)
    image = rom({0x200: body, 0x230: half(PUSH, 0x2001, POP, 0)})
    found = added(image, (0x200, 8, True), (0x230, 6, True))
    assert not [at for at in found if 0x200 <= at < 0x230]
    # ARM code that returns by itself is a function: a public decompilation has such code as one.
    alone = body[:8] + word(*[0xE5904000, 0xE2844001, 0xE5804000] * 2, 0xE12FFF1E)
    assert 0x208 in added(rom({0x200: alone, 0x230: half(PUSH, 0x2001, POP, 0)}), (0x200, 8, True), (0x230, 6, True))


def test_code_whose_first_bytes_are_letters_is_no_text():
    # ldr r5, [pc, #0x1b4]; add r5, r8; ldr r4, [r5]; ldr r2, [pc, #0x1b0]: `mMED,hlJ`
    code = half(0x4D6D, 0x4445, 0x682C, 0x4A6C, 0x2001, 0x3402, BX_LR)
    assert not missed._no_code(rom({0x200: code}), BASE + 0x200, len(code))
    assert missed._no_code(rom({0x200: b"\0Press start \0"}), BASE + 0x200, 4)


def test_what_stands_behind_a_functions_own_far_words_is_found():
    # ldr r0, [0x218]; bx lr, two words nothing loads, its own word, then a function that keeps r0
    first = word(0xE59F0010, 0xE12FFF1E, 0xF5D3, 0xE1F1, 0xD0030001, 0, 0x1234)
    behind = word(0xE92D0001, 0xE3A00001, 0xE8BD0001, 0xE12FFF1E)
    assert added(rom({0x200: first, 0x220: behind}), (0x200, 8, False)).get(0x220) == (16, False)


def test_arm_code_that_reads_its_stacked_arguments_is_a_function():
    # smull r12, r0, r1, r0; ldm sp, {r2, r3}; smlal r12, r0, r2, r3; bx lr
    code = word(0xE0C0C091, 0xE89D000C, 0xE0E0C392, 0xE12FFF1E)
    assert arm_flow.entry_note(arm_flow.read(code, BASE + 0x200, False)) is None


def test_arm_code_with_computed_jumps_ends_where_other_code_names_a_function():
    # add pc, pc, r1; ...; b the first word, twice: a pool names both
    mixer = word(*[0xE0844001] * 8, 0xE08FF001, *[0xE0844001] * 3, 0xEAFFFFF2)
    names = half(0x4801, 0x4902, BX_LR, 0) + word(BASE + 0x220, BASE + 0x220 + len(mixer))
    image = rom({0x200: names, 0x220: mixer * 2, 0x220 + 2 * len(mixer): half(PUSH, 0x2001, POP, 0)})
    found = added(image, (0x200, 6, True), (0x220 + 2 * len(mixer), 6, True))
    assert found.get(0x220) == (len(mixer), False) and found.get(0x220 + len(mixer)) == (len(mixer), False)


def test_the_thumb_half_of_the_start_code_is_a_function_up_to_its_calls_that_never_return():
    # the cartridge's branch to ldr r3, =0x080000CD; ldr r0, [0xd8]; bx r3: Thumb code there loads its own word, calls
    # main and exit, and nothing comes back to the pool behind it, which both halves load
    thumb = half(0x4903) + bl(0xCE, 0x200) + bl(0xD2, 0x210) + half(0)
    pool = word(0x03001000, 0x03002000, BASE + 0xCD)
    main = {0x200: half(PUSH, 0x2001, POP, 0), 0x210: half(PUSH, 0x2002, 0xE7FD, 0)}
    image = rom({0: word(0xEA00002E), 0xC0: word(0xE59F3018, 0xE59F000C, 0xE12FFF13), 0xCC: thumb + pool, **main})
    found = added(image, (0x200, 6, True))
    assert found[0xC0] == (12, False) and found[0xCC] == (0xE4 - 0xCC, True)
    # where no known code loads what is behind the call, nothing says that it doesn't come back
    image = rom({0: word(0xEA00002E), 0xC0: word(0xE59F3018, 0xE1A00000, 0xE12FFF13), 0xCC: thumb + pool, **main})
    assert 0xCC not in added(image, (0x200, 6, True))


def test_a_table_that_ends_in_a_jump_to_a_high_register_is_no_function_in_a_listed_one():
    # movs r0, #1; bx lr, then numbers that read as `strb`, `ldrb` and `bx sb`
    table = half(0x4655, 0x7369, 0x7877, 0x7977, 0x7A7A, 0x7B7B, 0x7675, 0x7271, 0x4748)
    image = rom({0x200: half(0x2001, BX_LR) + table + half(0)})
    false, grown, found = missed.complete(image, [(BASE + 0x200, 4 + len(table), True)])
    assert not grown and not found
    # a routine there that returns is still one, by another register too, and so are a far jump and libgcc's stubs
    for code in (half(0x2002, BX_LR), half(0x7802, 0x3001, 0x4671, 0x4708), half(0x4B00, 0x4718) + word(0x03001235),
                 half(0x4720, NOP)):
        image = rom({0x200: half(0x2001, BX_LR) + code})
        assert 0x204 in added(image, (0x200, 4 + len(code), True)), code.hex()


def test_an_epilogue_behind_a_loop_without_an_end_belongs_to_its_function():
    # push {r7, lr}; sub sp, #4; ldr r0, [pc]; b back; its pool; add sp, #4; pop {r7}; pop {r0}; bx r0
    loop = half(0xB580, 0xB081, 0x4800, 0xE7FD) + word(0x03001234)
    rest = half(0xB001, 0xBC80, 0xBC01, 0x4700)
    after = half(PUSH, 0x2001, POP, 0)
    image = rom({0x1F8: half(PUSH, 0x2001, POP, 0), 0x200: loop + rest, 0x214: after})
    assert added(image, (0x1F8, 6, True), (0x214, 6, True)).get(0x200) == (20, True)
    assert missed.entry_at(image, BASE + 0x200, BASE + 0x214) == (BASE + 0x214, True)
    # another frame's epilogue isn't this function's
    image = rom({0x1F8: half(PUSH, 0x2001, POP, 0), 0x200: loop + half(0xB002) + rest[2:], 0x214: after})
    assert added(image, (0x1F8, 6, True), (0x214, 6, True)).get(0x200) == (12, True)


def test_a_listed_start_in_the_pool_of_a_function_only_a_table_names_is_none():
    # push {lr}; ldr r0, [pc, #4]; pop; its pool, which was listed as the start of the function behind it
    first = half(PUSH, 0x4801, POP, 0) + word(0x08671BB0)
    second = half(PUSH, 0x2001, 0x3001, POP)
    names = word(BASE + 0x211, BASE + 0x21D)
    image = rom({0x200: half(PUSH, 0x2001, POP, 0), 0x210: first, 0x21C: second, 0x3000: names})
    false, _, found = missed.complete(image, [(BASE + 0x200, 6, True), (BASE + 0x218, 12, True)])
    assert false == {BASE + 0x218}
    assert [(a - BASE, size) for a, size, *_ in found] == [(0x210, 12), (0x21C, 8)]
    # one that known code calls is a function
    image = rom({0x200: caller(0x200, 0x218), 0x210: first, 0x21C: second, 0x3000: names})
    assert BASE + 0x218 not in missed.complete(image, [(BASE + 0x200, 8, True), (BASE + 0x218, 12, True)])[0]


def test_a_constant_listed_as_a_function_gives_way_to_the_short_function_that_loads_it():
    # ldr r1, [pc, #4]; movs r0, #1; strh r0, [r1]; bx lr; its constant, which was listed as a function of two
    # instructions. Only a table names the code, and it saves nothing, so its table word is no proof
    known = half(0x2001, BX_LR)
    leaf = half(0x4901, 0x2001, 0x8008, BX_LR) + word(0x03001234)
    parts = {0x200: known, 0x204: leaf, 0x210: half(PUSH, 0x2000, POP), 0x3000: word(BASE + 0x205)}
    listed = [(BASE + 0x200, 4, True), (BASE + 0x20C, 4, True), (BASE + 0x210, 6, True)]
    false, grown, found = missed.complete(rom(parts), listed)
    assert false == {BASE + 0x20C} and not grown and [f[:3] for f in found] == [(BASE + 0x204, 12, True)]
    # a project that has the constant as a function is told of both, and an import settles on the one function
    seen = missed.unlisted(rom(parts), [(at, at + size, thumb) for at, size, thumb in listed])
    assert [f["vram"] for f in seen["found"]] == [BASE + 0x204] and seen["inside"] == {BASE + 0x20C}
    # a start that code calls stays
    called = {**parts, 0x210: caller(0x210, 0x20C)}
    assert not missed.complete(rom(called), [*listed[:2], (BASE + 0x210, 8, True)])[0]
    # so does one with more in it than the constant, and one behind code that loads no word of it
    longer = {**parts, 0x210: half(0x2001, BX_LR)}
    assert not missed.complete(rom(longer), [listed[0], (BASE + 0x20C, 8, True)])[0]
    apart = {**parts, 0x204: half(0x2002, NOP, NOP, BX_LR) + half(0x2003, BX_LR)}
    assert not missed.complete(rom(apart), listed)[0]


def in_three_pieces():
    """One function listed as three, its return and a case behind that among them. Read up to the case, it is whole
    with its return; only then does its branch to the case show that this is part of it too."""
    first = half(PUSH, 0x2800, 0xD004, 0x2801, 0xD000, 0x2002)  # push; cmp #0; beq case; cmp #1; beq end; movs
    end, case = half(0x2100, POP), half(0x2101, 0xE7FB)  # movs; pop {pc} and movs; b end
    parts = {0x200: first, 0x20C: end, 0x210: case, 0x214: half(PUSH, 0x2001, POP, 0)}
    return rom(parts), [(BASE + at, 6 if at == 0x214 else len(code), True) for at, code in parts.items()]


def test_an_import_repeats_the_search_until_it_changes_nothing():
    image, listed = in_three_pieces()
    false, grown, added_ = missed.complete(image, listed)
    once = [(a, grown.get(a, size), thumb) for a, size, thumb in listed if a not in false]
    assert missed.complete(image, once)[0]  # one pass leaves a start that the next one shows to be none
    false, grown, added_ = missed.settled(image, listed)
    done = [(a, grown.get(a, size), thumb) for a, size, thumb in listed if a not in false]
    assert false == {BASE + 0x20C, BASE + 0x210} and grown == {BASE + 0x200: 0x14} and not added_
    left = missed.unlisted(image, [(a, a + size, thumb) for a, size, thumb in done])
    assert not any(left.values())
    # and the split itself does so
    fns = [gba_split.GbaFunction(f"f{a:x}", a, a - BASE, image[a - BASE:a - BASE + size], "", 2) for a, size, _ in listed]
    assert [(f.vram - BASE, f.size) for f in gba_split._completed(image, fns, lambda _: None)] == [(0x200, 0x14), (0x214, 6)]


def test_the_repeated_search_stops_when_two_readings_take_turns(monkeypatch):
    calls, said = [], []

    def turns(rom, functions, check=None, **_):
        calls.append(functions)
        here = (BASE + 0x200, 4, True)
        return ({here[0]}, {}, []) if here in functions else (set(), {}, [(*here, "again")])

    monkeypatch.setattr(missed, "complete", turns)
    missed.settled(rom({}), [(BASE + 0x100, 4, True)], log=said.append)
    assert len(calls) == missed.PASSES and len(said) == 1 and f"after {missed.PASSES} passes" in said[0]
    calls.clear()
    monkeypatch.setattr(missed, "complete", lambda *_, **__: calls.append(1) or (set(), {}, []))
    assert missed.settled(rom({}), [(BASE + 0x100, 4, True)], log=said.append) == (set(), {}, [])
    assert len(calls) == 1 and len(said) == 1


MENU = b"CHOOSE A GARAGE#\0VEHICLE DEPOT#\0MISSION FAILED#\0CONTINUE THE GAME#\0PASSWORD PLEASE#\0"


def test_a_start_in_the_middle_of_text_is_none():
    # the "AG" of "GARAGE" is `bx r8`: the entry's own four bytes don't show that it is text, those around it do
    code = {0x200: half(PUSH, 0x2001, POP), 0x300: MENU, 0x208: half(0x4800, BX_LR) + word(BASE + 0x30A)}
    listed = [(BASE + 0x200, 6, True), (BASE + 0x208, 8, True), (BASE + 0x30A, 4, True)]
    false, _, found = missed.complete(rom(code), listed)
    assert missed.unlisted(rom(code), [(a, a + size, thumb) for a, size, thumb in listed])["data"] == {BASE + 0x30A}
    assert BASE + 0x30A in false and not any(0x300 <= a - BASE < 0x360 for a, *_ in found)
    assert BASE + 0x200 not in false


def test_a_function_beside_text_is_one():
    code = rom({0x300: MENU, 0x300 + len(MENU) + len(MENU) % 2: half(PUSH, 0x2001, POP)})
    at = 0x300 + len(MENU) + len(MENU) % 2
    assert missed.complete(code, [(BASE + 0x200, 6, True), (BASE + at, 6, True)])[0] & {BASE + at} == set()


def test_a_lone_start_far_behind_the_code_that_is_no_function_is_none():
    numbers = half(*(0x1C00 + n * 37 % 0x3FF for n in range(64)))  # never returns
    whole = half(PUSH, 0x2001, POP)
    listed = [(BASE + 0x200, 6, True), (BASE + 0x40000, 128, True), (BASE + 0x80000, 6, True)]
    image = rom({0x200: whole, 0x40000: numbers + half(0xDE00, 0xE800), 0x80000: whole}, 0x100000)
    false = missed.complete(image, listed)[0]
    assert missed.unlisted(image, [(a, a + size, thumb) for a, size, thumb in listed])["data"] == {BASE + 0x40000}
    assert BASE + 0x40000 in false and not false & {BASE + 0x200, BASE + 0x80000}


def test_the_sdks_own_bytes_say_how_long_its_assembly_is(monkeypatch):
    # Thumb `add r2, pc, #0; bx r2`, the rest in ARM: cut in two, the second half read as Thumb
    routine = bytes.fromhex("00a21047") + word(0xE0832190, 0xE2830000, 0xE12FFF1E)
    image = rom({0x200: half(PUSH, 0x2001, POP), 0x208: routine})
    monkeypatch.setattr(missed.sdk_library, "extents", lambda rom, functions, base: {
        a: 16 for a, _ in functions if rom[a - base:a - base + 16] == routine})
    false, grown, found = missed.complete(image, [(BASE + 0x200, 6, True), (BASE + 0x208, 4, True), (BASE + 0x20C, 12, True)])
    assert grown[BASE + 0x208] == 16 and BASE + 0x20C in false and BASE + 0x208 not in false
    assert not any(0x208 <= a - BASE < 0x218 for a, *_ in found)


def test_a_main_the_start_code_calls_through_a_register_never_returns():
    # ARM: ldr r1, =main; mov lr, pc; bx r1; b back. Thumb main: push; a call; b to the call again, for ever
    start = word(0xE59F1008, 0xE1A0E00F, 0xE12FFF11, 0xEAFFFFFB, BASE + 0x221)
    main = half(PUSH) + bl(0x222, 0x300) + half(0xE7FC)
    image = rom({0x200: start, 0x220: main, 0x300: half(BX_LR)})
    assert added(image, (0x200, len(start), False), (0x300, 2, True))[0x220] == (len(main), True)


def two_halves(caller_of_the_second: bool = False) -> tuple[bytes, list[tuple[int, int, bool]]]:
    """A function too long for `b`: it goes into its far half by `bl`, and that half comes back into the first."""
    body = bytearray(half(NOP) * 0x900)
    body[0:6] = half(PUSH, 0x2800, 0xD001)  # push {lr}; cmp r0, #0; beq over the jump
    body[6:10] = bl(0x216, 0x210 + 0x1000)
    body[0x1000:0x1000 + 4] = bl(0x1210, 0x21A)  # the far half: straight back into the first
    body[0x1200 - 2:0x1200] = half(POP)
    body[0x1004:0x1008] = half(0xD1FC, 0xE0FA)  # bne back; b to the return
    parts = {0x200: caller(0x200, 0x210), 0x210: bytes(body)}
    listed = [(0x200, 8, True), (0x210, 0xF00, True), (0x1210, 0x200, True)]
    if caller_of_the_second:
        parts[0x3000] = caller(0x3000, 0x1210)
        listed.append((0x3000, 8, True))
    return rom(parts), [(BASE + at, size, thumb) for at, size, thumb in listed]


def test_a_long_function_listed_as_two_halves_is_one():
    image, listed = two_halves()
    false, grown, found = missed.settled(image, listed)
    assert false == {BASE + 0x1210} and grown[BASE + 0x210] == 0x1200 and not found
    # a half another function calls is a function
    image, listed = two_halves(caller_of_the_second=True)
    assert BASE + 0x1210 not in missed.complete(image, listed)[0]
