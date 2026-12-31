"""The deep pass drops an argument the target cannot be passing, and keeps one its argument register still holds.

Until decomp-repair 0.6.1323 a value the target stored from $a0 before the call was dropped as m2c's leftover. In 4,239
matched functions such a value was a real argument 501 times against 125 (decomp-repair #8713), so it is kept now: the
drop is offered only when the register can't hold the argument.
"""
from decompnet.app import draft_repairs

SOURCE = '''void put(void);
extern u8 D_X;
extern u8 D_Y;

void f(void) {
    D_Y = D_X;
    put(D_X);
}
'''
ASM = '''glabel f
/* 0 */  lui        $a0, %hi(D_X)
/* 4 */  lbu        $a0, %lo(D_X)($a0)
/* 8 */  lui        $at, %hi(D_Y)
/* c */  sb         $a0, %lo(D_Y)($at)
/* 10 */  jal        put
/* 14 */  nop
'''


def _offers(source, asm):
    return draft_repairs.variants(source, 'f', 'mips', asm, limit=None)


def test_an_argument_outside_the_argument_registers_is_dropped():
    assert any('    put();' in t for t in _offers(SOURCE, ASM.replace('$a0', '$v0')))


def test_a_stored_value_still_in_the_argument_register_is_kept():
    assert not any('put();' in t for t in _offers(SOURCE, ASM))


MULTI = '''void put(void);
void other(void);
extern u8 D_X;
extern u8 D_Y;

void f(void) {
    D_Y = D_X;
    put(D_X);
    other(D_X);
}
'''
MULTI_ASM = '''glabel f
/* 0 */  lui        $a0, %hi(D_X)
/* 4 */  lbu        $a0, %lo(D_X)($a0)
/* 8 */  lui        $at, %hi(D_Y)
/* c */  sb         $a0, %lo(D_Y)($at)
/* 10 */  jal        put
/* 14 */  nop
/* 18 */  lui        $a0, %hi(D_X)
/* 1c */  lbu        $a0, %lo(D_X)($a0)
/* 20 */  sb         $a0, %lo(D_Y)($at)
/* 24 */  jal        other
/* 28 */  nop
'''


def test_a_stray_argument_is_dropped_at_every_callee_together():
    # A leftover argument passed to several callees: each callee alone scored the same as the draft, only all of them
    # together were exact (decomp-repair 0.5.345).
    texts = _offers(MULTI, MULTI_ASM.replace('$a0', '$v0'))
    assert any('put();' in t and 'other();' in t for t in texts)


def test_no_callee_loses_an_argument_its_register_holds():
    assert not any('put();' in t or 'other();' in t for t in _offers(MULTI, MULTI_ASM))
