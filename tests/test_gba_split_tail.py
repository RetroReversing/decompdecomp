"""Cutting off a second function that luvdis left as `.byte` rows after the first one's literal pool."""
import struct

from decompnet import consoles
from decompnet.consoles.gba import candidates
from decompnet.consoles.gba.split import split_function

BASE = 0x08000000
FIRST = struct.pack('<2H', 0xB500, 0xBD00) + struct.pack('<I', 0x08000200)  # push {lr}; pop {pc}; pool
# ldr r0, [r1, #0]; cmp r0, #0; beq +1; subs r0, #1; bx lr; padding
SECOND = struct.pack('<6H', 0x6808, 0x2800, 0xD000, 0x3801, 0x4770, 0x0000)
ROW = {'name': 'sub_08000100', 'vram': 0x08000100, 'target': FIRST + SECOND, 'meta': '{"thumb": true}',
       'asm': '\tthumb_func_start sub_08000100\nsub_08000100:\n\tpush {lr}\n\tpop {pc}\n'
              '_08000104: .4byte 0x08000200\n\t.byte ' + ', '.join(f'0x{b:02X}' for b in SECOND) + '\n'}


def test_the_bytes_after_the_pool_become_a_function_with_instructions():
    head, tail = split_function(ROW, 0x08000108, 'sub_08000108')
    assert head.code == FIRST and tail.code == SECOND[:-2]  # (without the alignment behind it)
    assert head.asm.rstrip().endswith('_08000104: .4byte 0x08000200') and '.byte' not in head.asm
    assert '.byte' not in tail.asm
    for line in ('ldr r0, [r1]', 'cmp r0, #0', 'beq .Lcut_8', 'subs r0, #1', '.Lcut_8:', 'bx lr'):
        assert line in tail.asm, tail.asm


def test_a_cut_inside_a_byte_row_and_a_tail_that_is_no_function_keep_their_bytes():
    row = dict(ROW, asm=ROW['asm'].replace('_08000104: .4byte 0x08000200\n\t.byte ', '\t.byte 0x00, 0x02, 0x00, 0x08, '))
    head, tail = split_function(row, 0x08000108, 'sub_08000108')
    assert head.asm.rstrip().endswith('.byte 0x00, 0x02, 0x00, 0x08') and 'bx lr' in tail.asm
    data = dict(ROW, target=FIRST + b'\xff' * 12,
                asm=ROW['asm'].rsplit('\t.byte', 1)[0] + '\t.byte ' + ', '.join(['0xFF'] * 12) + '\n')
    _, tail = split_function(data, 0x08000108, 'sub_08000108')
    assert '.byte 0xFF' in tail.asm


def test_a_second_function_with_calls_and_a_pool_becomes_instructions_too():
    """`_thumb_listing` refuses calls and pools, so such a tail stayed `.byte` rows: no rule that reads the target's
    assembly could fire on it."""
    # push {r4, lr}; ldr r4, [pc, #8]; adds r0, r4, #0; bl (the first function); pop {r4}; pop {r0}; bx r0; the pool
    code = struct.pack('<8HI', 0xB510, 0x4C03, 0x1C20, 0xF7FF, 0xFFF7, 0xBC10, 0xBC01, 0x4700, 0x03000780)
    row = dict(ROW, target=FIRST + code,
               asm=ROW['asm'].rsplit('\t.byte', 1)[0] + '\t.byte ' + ', '.join(f'0x{b:02X}' for b in code) + '\n')
    head, tail = split_function(row, 0x08000108, 'func_08000108')
    assert '.byte' not in tail.asm and tail.asm.startswith('\tthumb_func_start func_08000108\nfunc_08000108:')
    for line in ('push {r4, lr}', '@ =0x03000780', 'bl sub_08000100', 'bx r0', '.4byte 0x03000780'):
        assert line in tail.asm, tail.asm
    # a first function stored as bytes is read again as well
    row['asm'] = '\tthumb_func_start sub_08000100\n\t.byte ' + ', '.join(f'0x{b:02X}' for b in FIRST + code) + '\n'
    head, tail = split_function(row, 0x08000108, 'func_08000108')
    assert 'push {lr}' in head.asm and 'bl sub_08000100' in tail.asm


def test_the_alignment_after_a_final_b_is_no_part_of_the_function():
    """-freorder-blocks ends a function in `b <epilogue>`; the halfword aligning the next one was kept and read as
    `movs r0, r0`, which no C compiles to."""
    # push {lr}; cmp r0, #0; beq (the block after the epilogue); pop {pc}; movs r0, #1; b (the pop); 0000
    code = struct.pack('<7H', 0xB500, 0x2800, 0xD000, 0xBD00, 0x2001, 0xE7FC, 0x0000)
    base = 0x08000100 + 2  # (starting 2 mod 4, so the padding ends on a word)
    rom = bytes(base - BASE) + code + struct.pack('<2H', 0xB500, 0xBD00)
    [(_, end, body), _] = candidates.bodies(rom, [base, base + len(code)])
    assert end == base - BASE + len(code) - 2 and body[-1].mnemonic == 'b'
    assert candidates.padding_after_branch(code, base) == len(code) - 2
    note = consoles.get('gba').split_note({'target': code, 'vram': base, 'meta': '{"thumb": true}'})
    assert f'0x{base + len(code) - 2:08X}' in note


def test_a_halfword_that_is_branched_to_or_loaded_is_kept():
    base = 0x08000100 + 2
    branched = struct.pack('<7H', 0xB500, 0x2800, 0xD003, 0xBD00, 0x2001, 0xE7FC, 0x0000)  # beq to the 0000
    assert candidates.padding_after_branch(branched, base) is None
    # ldr r0, [pc, #0]; b; then the pool word it loads, whose upper half is 0
    loaded = struct.pack('<3H', 0x4800, 0xE7FD, 0xE7FF) + struct.pack('<H', 0x0000)
    assert candidates.padding_after_branch(loaded, 0x08000100) is None
    assert candidates.padding_after_branch(struct.pack('<2H', 0x4770, 0x0000), 0x08000100) is None  # after a return
