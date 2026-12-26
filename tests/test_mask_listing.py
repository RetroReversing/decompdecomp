"""A `lui` whose value is OR-ed into a register is a mask, not half of an address (rom/split.py, masks_as_numbers)."""
import pytest

from decompnet import seeds
from decompnet.app import repair_asm
from decompnet.rom import split


def listing(*rows):
    out = ['glabel f']
    for k, (word, op, operands) in enumerate(rows):
        if op == 'label':
            out.append(f'.L{0x80100000 + 4 * operands:08X}:')
            continue
        at = 4 * sum(o != 'label' for _, o, _ in rows[:k])
        out.append(f'/* {0x1000 + at:X} {0x80100000 + at:08X} {word:08X} */  {op:<10} {operands}')
    return '\n'.join([*out, 'endlabel f'])


MASK = (0x3C028000, 'lui', '$v0, %hi(D_80000001)')
JOIN = (0x00A22825, 'or', '$a1, $a1, $v0')
STEP = (0x24A50001, 'addiu', '$a1, $a1, %lo(D_80000001)')
END = [(0x03E00008, 'jr', '$ra'), (0, 'nop', '')]


def test_an_ored_upper_half_and_the_low_half_paired_with_it_are_numbers():
    text = split.masks_as_numbers(listing(MASK, JOIN, STEP, *END))
    assert '$v0, (0x80000000 >> 16)' in text and '$a1, $a1, 0x1' in text and 'D_80000001' not in text
    assert split.masks_as_numbers(text) == text
    assert split.draft_asm(listing(MASK, JOIN, STEP, *END), 'f', 0x80100000).count('D_80000001') == 0
    assert 'D_80000001' not in repair_asm.apply(listing(MASK, JOIN, STEP, *END), {}, '')
    # a negative step
    down = (0x24A5FFFF, 'addiu', '$a1, $a1, %lo(D_7FFFFFFF)')
    assert '$a1, $a1, -0x1' in split.masks_as_numbers(listing((0x3C028000, 'lui', '$v0, %hi(D_7FFFFFFF)'), JOIN, down, *END))


@pytest.mark.parametrize('rows', [
    [MASK, (0x24420001, 'addiu', '$v0, $v0, %lo(D_80000001)'), JOIN],  # an address, then OR-ed
    [MASK, (0x00451021, 'addu', '$v0, $v0, $a1'), STEP],  # indexed
    [MASK, JOIN, STEP, MASK, (0x90430001, 'lbu', '$v1, %lo(D_80000001)($v0)')],  # an address at the function's other place
    [MASK, (0x10A00002, 'beqz', '$a1, .L80100010'), JOIN, STEP],  # not followed past a branch
    # a physical address made uncached: the repairs of the SDK's own routines read that name
    [(0x3C02A000, 'lui', '$v0, %hi(D_A0000000)'), (0x00821025, 'or', '$t0, $a0, $v0'), (0x8D020000, 'lw', '$v0, %lo(D_A0000000)($t0)')],
    [MASK, (0x00021025, 'or', '$v0, $zero, $v0'), STEP],  # a copy
])
def test_an_address_keeps_its_name(rows):
    text = listing(*rows, *END)
    assert split.masks_as_numbers(text) == text


def test_the_draft_keeps_the_loops_step():
    rows = [(0x00002825, 'move', '$a1, $zero'), MASK, (0x00822025, 'or', '$a0, $a0, $v0'), (0, 'label', 3), STEP,
            (0x28A20014, 'slti', '$v0, $a1, 0x14'), (0x1440FFFD, 'bnez', '$v0, .L8010000C'), (0, 'nop', ''),
            (0x03E00008, 'jr', '$ra'), (0x00801025, 'move', '$v0, $a0')]
    if not seeds.available():
        pytest.skip('m2c is not installed')
    draft = seeds.generate_from_asm(listing(*rows), 'f', 'gcc-2.7.2-kmc')
    assert 'D_80000001' not in draft and '+= 1' in draft and '0x80000000' in draft
