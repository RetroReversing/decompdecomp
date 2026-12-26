"""Bytes and halfwords stored in the frame that m2c would pass to the next call (seeds.narrow_stack_stores_are_locals)."""
import pytest

from decompnet import seeds

local = seeds.narrow_stack_stores_are_locals

RECORD = """glabel f
addiu $sp, $sp, -0x40
sw $ra, 0x38($sp)
move $s0, $a0
sw $zero, 0x10($sp)
jal first
sw $zero, 0x14($sp)
move $a1, $s0
addiu $v0, $zero, 0x6
sb $v0, 0x18($sp)
addiu $v0, $zero, 0x9
sh $v0, 0x1A($sp)
jal copyVec3
addiu $a0, $sp, 0x1C
jal use
addiu $a0, $sp, 0x1C
lw $ra, 0x38($sp)
jr $ra
addiu $sp, $sp, 0x40
"""
STRUCT = """glabel f
addiu $sp, $sp, -0x20
sw $ra, 0x18($sp)
lb $v0, 0x0($a0)
lb $v1, 0x1($a0)
sb $v0, 0x10($sp)
jal use
sb $v1, 0x11($sp)
lw $ra, 0x18($sp)
jr $ra
addiu $sp, $sp, 0x20
"""


def test_a_store_past_a_word_no_argument_fills_is_a_local():
    assert 'lb $zero, 0x18($sp)\nsb $v0, 0x18($sp)' in local(RECORD)


def test_a_small_struct_in_the_arguments_area_stays_an_argument():
    assert local(STRUCT) == STRUCT
    indexed = STRUCT.replace('lw $ra', 'addu $v0, $sp, $v0\nlbu $v0, 0x10($v0)\nlw $ra')
    assert 'lb $zero, 0x10($sp)\nsb $v0, 0x10($sp)' in local(indexed)  # an array the function indexes is not


def test_the_load_never_lands_in_a_delay_slot():
    text = RECORD.replace('sb $v0, 0x18($sp)\n', '').replace('jal use\naddiu $a0, $sp, 0x1C', 'jal use\nsb $v0, 0x18($sp)')
    text = text.replace('sh $v0, 0x1A($sp)\n', '')
    assert 'lb $zero, 0x18($sp)\njal use\nsb $v0, 0x18($sp)' in local(text)


def test_nothing_is_added_where_m2c_already_knows():
    assert local(RECORD.replace('addiu $a0, $sp, 0x1C', 'addiu $a0, $sp, 0x18')) == RECORD.replace(
        'addiu $a0, $sp, 0x1C', 'addiu $a0, $sp, 0x18')
    leaf = RECORD.replace('jal', 'beqz')
    assert local(leaf) == leaf


@pytest.mark.skipif(not seeds.available(), reason='m2c is not installed')
def test_the_draft_keeps_the_records_first_members():
    draft = seeds.run_m2c(RECORD, 'f', 'mips-gcc-c', valid=True, strict=True)
    lines = [line.strip() for line in draft.splitlines()]
    assert 'sp18 = 6;' in lines and 'sp1A = 9;' in lines and 'sp18;' not in lines
    assert 'copyVec3(&sp1C, arg0);' in lines
    as_before = seeds.run_m2c(RECORD, 'f', 'mips-gcc-c', valid=True, strict=True, options=(seeds.STACK_ARGUMENTS,))
    assert 'copyVec3(&sp1C, arg0, 6, 9);' in as_before
