"""An unaligned word of a global through one base register, for m2c (m2c_unaligned_symbols.py), on homemade listings."""
import pytest

from decompnet import seeds
from decompnet.m2c_unaligned_symbols import applies, one_address

PAIR = """glabel copy
/* 0 80000000 3C018010 */  lui        $at, %hi(D_80100000)
/* 4 80000004 00220821 */  addu       $at, $at, $v0
/* 8 80000008 88230000 */  lwl        $v1, %lo(D_80100000)($at)
/* C 8000000C 3C018010 */  lui        $at, %hi(D_80100000 + 0x3)
/* 10 80000010 00220821 */  addu       $at, $at, $v0
/* 14 80000014 98230003 */  lwr        $v1, %lo(D_80100000 + 0x3)($at)
/* 18 80000018 AC830000 */  sw         $v1, 0x0($a0)
"""


def code(asm):
    return [line.split('*/')[-1].strip() for line in asm.splitlines() if '*/' in line]


def test_the_two_halves_share_one_address():
    assert code(one_address(PAIR)) == [
        'lui $at, %hi(D_80100000)', 'addiu $at, $at, %lo(D_80100000)', 'addu $at, $at, $v0', 'lwl $v1, 0($at)', 'lwr $v1, 3($at)',
        'sw         $v1, 0x0($a0)']
    plain = '\n'.join(line for line in PAIR.splitlines() if 'addu ' not in line)
    assert code(one_address(plain))[:4] == ['lui $at, %hi(D_80100000)', 'addiu $at, $at, %lo(D_80100000)', 'lwl $v1, 0($at)', 'lwr $v1, 3($at)']
    assert 'swr $v1, 3($at)' in one_address(PAIR.replace('lwl', 'swl').replace('lwr', 'swr'))


def test_only_a_listing_with_such_a_pair_is_drafted_again():
    assert applies(PAIR) and not applies(PAIR.replace('lwr', 'lw')) and not applies('')


def test_a_half_named_after_another_symbol_is_the_same_word():
    other = PAIR.replace('D_80100000 + 0x3', 'D_80100004 + 0x1').replace('(D_80100000)', '(D_80100000 + 0x2)')
    assert '%lo(D_80100000 + 0x2)' in one_address(other) and 'lwr $v1, 3($at)' in one_address(other)


def test_a_little_endian_pair_starts_at_its_second_half():
    little = PAIR.replace('(D_80100000)', '(X)').replace('(D_80100000 + 0x3)', '(D_80100000)').replace('(X)', '(D_80100000 + 0x3)')
    assert code(one_address(little))[3:5] == ['lwl $v1, 3($at)', 'lwr $v1, 0($at)'] and '%hi(D_80100000)' in one_address(little)


@pytest.mark.parametrize('old, new', [
    ('D_80100000 + 0x3', 'D_80100000 + 0x7'),  # another word's half
    ('D_80100000 + 0x3', 'gOther + 0x3'),  # an address the name doesn't give
    ('lwr        $v1', 'lwr        $a1'),
    ('/* 14 80000014 98230003 */  lwr', '/* 14 80000014 98230003 */  lw'),
    ('/* C 8000000C', '/* 0 0 0 */  addiu $at, $zero, 1\n/* C 8000000C'),  # $at has another value between them
    ('/* C 8000000C', '.L8000000C:\n/* C 8000000C'),
])
def test_anything_else_is_left_alone(old, new):
    assert (changed := PAIR.replace(old, new)) != PAIR and one_address(changed) == changed


def test_m2c_drafts_the_copy():
    if not seeds.available():
        pytest.skip('m2c is not installed')
    draft = seeds.generate_from_asm(PAIR + '  jr $ra\n  nop\n', 'copy', 'gcc-2.7.2-kmc', valid=True)
    assert draft and 'M2C_UNALIGNED32' in draft and 'D_80100000' in draft and 'M2C_ERROR' not in draft
