"""A shared call tail written out per arm, so m2c keeps the stack arguments each arm stores (m2c_call_tails)."""
import pytest

from decompnet import m2c_call_tails, seeds

# two arms of a switch-like branch: each stores the first stack argument and jumps into one shared call
ASM = """glabel func_80000000
addiu      $sp, $sp, -0x28
sw         $ra, 0x20($sp)
beqz       $a0, .L80000028
nop
addiu      $v0, $zero, 0x1
sw         $v0, 0x10($sp)
j          .L80000034
addiu      $v1, $zero, 0x3
.L80000028:
addiu      $v0, $zero, 0x2
sw         $v0, 0x10($sp)
addiu      $v1, $zero, 0x4
.L80000034:
sw         $v1, 0x14($sp)
addiu      $a0, $zero, 0x0
addiu      $a1, $zero, 0x0
addiu      $a2, $zero, 0x0
jal        func_80001000
addiu      $a3, $zero, 0x0
lw         $ra, 0x20($sp)
jr         $ra
addiu      $sp, $sp, 0x28
"""


def test_each_jump_into_a_shared_tail_gets_its_own_call():
    out = m2c_call_tails.write_out(ASM)
    assert out.count("jal        func_80001000") == 2
    # the jump's delay slot runs first, then the tail, then a jump past the call
    arm = out.split("sw         $v0, 0x10($sp)")[1]
    assert arm.split()[:4] == ["addiu", "$v1,", "$zero,", "0x3"]
    assert "j .Lcall_tail_0" in out and ".Lcall_tail_0:\nlw         $ra" in out


def test_tails_without_split_stack_arguments_are_left_alone():
    plain = ASM.replace("sw         $v0, 0x10($sp)\n", "")
    assert m2c_call_tails.write_out(plain) == plain
    branching = ASM.replace("addiu      $a0, $zero, 0x0\n", "beqz       $a1, .L80000028\nnop\n")
    assert m2c_call_tails.write_out(branching) == branching


@pytest.mark.skipif(not seeds.available(), reason="m2c is not installed")
def test_the_draft_keeps_every_arms_stack_arguments():
    draft = seeds.run_m2c(ASM, "func_80000000", "mips-gcc-c", valid=True)
    assert "func_80001000(0, 0, 0, 0, 1, 3)" in draft and "func_80001000(0, 0, 0, 0, 2, 4)" in draft


WHOLE = ASM.replace("sw         $v1, 0x14($sp)\n", "")


def test_arms_that_share_only_the_call_are_written_out_when_asked():
    assert m2c_call_tails.write_out(WHOLE) == WHOLE  # m2c mostly reads these right
    assert m2c_call_tails.write_out(WHOLE, whole=True).count("jal        func_80001000") == 2


@pytest.mark.skipif(not seeds.available(), reason="m2c is not installed")
def test_a_stack_argument_m2c_cannot_find_is_found_in_each_arm():
    # with the prototype known, m2c looks for the fifth argument in the block of the `jal` alone and gives up
    context = "typedef signed int s32;\nvoid func_80001000(s32, s32, s32, s32, s32);\n"
    draft = seeds.run_m2c(WHOLE, "func_80000000", "mips-gcc-c", context, valid=True, strict=True)
    assert "func_80001000(0, 0, 0, 0, 1)" in draft and "func_80001000(0, 0, 0, 0, 2)" in draft


def test_arguments_the_prototype_does_not_take_are_dropped():
    fix = seeds.known_call_arguments
    assert fix("    f(1, x, /* extra? */ 0);\n") == "    f(1, x);\n"
    kept = "    f(1, /* extra? */ next());\n"  # a call has effects: not dropped
    assert fix(kept) == kept
    assert fix("    f(g(2, /* extra? */ 3), 1);\n") == "    f(g(2), 1);\n"


def test_the_two_words_of_a_64_bit_argument_are_one_value():
    fix = seeds.known_call_arguments
    assert fix("f(a, /* u64+0x0 */ 0, /* u64+0x4 */ 0, b);") == "f(a, 0, b);"
    assert fix("f(/* u64+0x0 */ 1, /* u64+0x4 */ 0x10U);") == "f(0x100000010ULL);"
    assert fix("f(/* u64+0x0 */ *p, /* u64+0x4 */ M2C_FIELD(p, s32 *, 4));") == "f(*(u64 *)p);"
    assert fix("f(/* s64+0x0 */ M2C_FIELD(p, s32 *, 0x50), /* s64+0x4 */ M2C_FIELD(p, s32 *, 0x54));") == "f(M2C_FIELD(p, s64 *, 0x50));"
    assert fix("f(/* u64+0x0 */ hi, /* u64+0x4 */ lo);") == "f(((u64) (u32) (hi) << 32) | (u32) (lo));"
    plain = "f(a, b);\n"
    assert fix(plain) == plain
