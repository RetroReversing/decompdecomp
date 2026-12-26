"""What a MIPS function computes, across its branches (arch/mips_flow.py)."""
from decompnet.arch.mips_flow import Flow, add, negated
from decompnet.arch.mips_values import HI16, LO16


def test_a_store_is_read_as_the_expression_it_keeps():
    #         lw $v0,4($a0)  sll $v1,$a1,2  addu $v0,$v0,$v1  jr $ra      sw $v0,8($a0)
    flow = Flow([0x8C820004, 0x00051880, 0x00431021, 0x03E00008, 0xAC820008], {})
    size, base, offset, value = flow.stores[4]
    assert size == (4, False) and base == ('param', 0) and offset == 8
    assert ('load', (4, True, False), ('param', 0), 4) in value and any(isinstance(v, tuple) and ('param', 1) in v for v in value)


def test_a_register_two_paths_set_differently_is_a_join_and_one_they_agree_on_is_known():
    #         li $t0,3    beqz $a0,+3  li $v0,1    j-less: addiu $v0,$zero,2   sw $v0,0($a1)  sw $t0,4($a1)  jr $ra  nop
    flow = Flow([0x24080003, 0x10800002, 0x24020001, 0x24020002, 0xACA20000, 0xACA80004, 0x03E00008, 0], {})
    assert flow.stores[4][3][0] == 'phi'
    assert flow.stores[5][3] == ('int', 3)


def test_a_test_is_the_condition_its_branch_is_taken_on():
    flow = Flow([0x8C820004, 0x14400002, 0, 0xAC800008, 0x03E00008, 0], {})  # lw $v0,4($a0); bnez $v0,+2; nop; sw $zero,8($a0)
    condition, goes = flow.tests[1]
    assert goes == 4 and negated(negated(condition)) == condition != negated(condition)


def test_adding_numbers_folds_them():
    assert add(('int', 3), ('int', 4)) == ('int', 7)


def test_a_way_out_is_followed_alone_to_what_it_stores():
    # beqz $a1,+3 / li $v0,1; j 6 (own body) / sw $zero,0($a0); sw $v0,0($a0); jr $ra; nop
    code = [0x10A00003, 0x24020001, 0x08000006, 0xAC800004, 0xAC820000, 0, 0x03E00008, 0]
    flow = Flow(code, {}, 0)
    [(size, base, offset, value)] = flow.way_out(0, True)
    assert size == (4, False) and base == ('param', 0) and (offset, value) == (0, ('int', 1))
    [(_, _, offset, value)] = flow.way_out(0, False)
    assert (offset, value) == (4, ('int', 0))


def test_an_index_added_to_the_high_half_stays_in_the_address():
    # sll $v0, $a0, 3; lui $at, %hi(T); addu $at, $at, $v0; lw $v0, %lo(T)($at); jr $ra; nop
    words = [0x000410c0, 0x3c010000, 0x00220821, 0x8c220000, 0x03e00008, 0]
    flow = Flow(words, {1: (HI16, 'T', 0), 3: (LO16, 'T', 4)})
    assert flow.loads[3] == ((4, True, False), ('op', '+', ('op', '*', ('param', 0), ('int', 8)), ('address', 'T', 4)), 0)


def test_a_switch_s_arms_start_with_what_the_registers_held_at_its_jump():
    # move $s0,$a0; jr $v0; nop; lw $v0,4($s0); jr $ra; nop
    flow = Flow([0x00808025, 0x00400008, 0, 0x8E020004, 0x03E00008, 0], {})
    assert flow.loads[3] == ((4, True, False), ('param', 0), 4)


def test_an_outer_loop_s_counter_is_one_value_in_the_inner_loop_too():
    """The first way round the inner loop still has its start, which kept the two apart although nothing sets it there."""
    # s1 = 0; do { s0 = 0; do { *a0 = s1; s0++; } while (s0 < a1); s1++; } while (s1 < a1);
    flow = Flow([0x00008821, 0x00008021, 0xAC910000, 0x26100001, 0x0205102A, 0x1440FFFC, 0,
                 0x26310001, 0x0225102A, 0x1440FFF7, 0, 0x03E00008, 0], {})
    assert flow.stores[2][3] == ('phi', 1, 17)
    assert flow.defined[7][1] == ('op', '+', ('phi', 1, 17), ('int', 1))
    assert flow.defined[3][1] == ('op', '+', ('phi', 2, 16), ('int', 1))
