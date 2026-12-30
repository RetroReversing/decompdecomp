"""What the look-alike fit (app/twin_evidence.py) reads from a listing to write into a source."""
from types import SimpleNamespace

from decompnet.app import twin_adapt, twin_evidence, twin_statements
from decompnet.arch import mips_values

A2, V0 = 6, 2


def li(rt, value):
    return 9 << 26 | rt << 16 | value & 0xffff


def sh(rt, offset, base=A2):
    return 41 << 26 | base << 21 | rt << 16 | offset


def body(source, words, pairs=None, refs=None):
    return SimpleNamespace(source=source, words=words, refs=refs or {}, pairs=pairs or {})


def test_a_store_lined_up_with_another_member_does_not_take_its_value():
    """`sh $zero, 0xC($a2)` paired with the target's `sh $v0, 8($a2)` was rewritten to store its 78."""
    source = 'void f(u8 *p) {\n*(s16 *) (p + 0xC) = 0;\n}'
    ours = body(source, [sh(0, 0xC)], {0: 1})
    target = body('', [li(V0, 78), sh(V0, 8), sh(0, 0xC)])
    assert twin_evidence.Statements(ours, target, {0: 2}, str).values() == []
    ours.pairs = {0: 2}
    assert twin_evidence.Statements(body(source.replace('= 0;', '= 5;'), [li(V0, 5), sh(V0, 0xC)], {1: 2}), target, {1: 2}, str).values()


def test_a_call_lined_up_with_another_callee_keeps_its_arguments():
    source = 'void f(void) {\ng(1);\n}'
    words = [3 << 26, li(4, 1)]
    ours = body(source, words, {0: 0}, {0: (4, 'g', 0)})
    other = body('', [3 << 26, li(4, 9)], refs={0: (4, 0x80001000, 0)})
    names = {0x80001000: 'h'}.get
    assert twin_evidence.Statements(ours, other, {0: 2}, lambda a, call=False: names(a)).values() == []
    assert twin_evidence.Statements(ours, other, {0: 2}, lambda a, call=False: 'g').values()


def test_a_register_set_again_no_longer_holds_the_pointer():
    seen = twin_evidence.Statements(body('', []), body('', [sh(0, 0), 32 << 26 | A2 << 16, sh(0, 4), 3 << 26, 0]), {}, str)
    exprs = {A2: [(0, 'obj')]}
    assert seen._held(exprs, A2, 1) == 'obj'
    assert seen._held(exprs, A2, 2) is None


def test_values_after_a_likely_branch_or_a_call_through_a_register():
    """A likely branch's delay slot does not run on the way through, and `jalr` changes what `jal` does."""
    beql = 20 << 26 | V0 << 21 | 8
    assert mips_values.read([li(V0, 3), beql, li(V0, 7), sh(V0, 0)], {})[0][3][1] == ('int', 3)
    jalr = 0x0320f809  # jalr $t9
    assert mips_values.read([li(V0, 3), jalr, 0, sh(V0, 0)], {})[0][3][1] is None
    assert mips_values.written(sh(V0, 0)) is None and mips_values.written(li(V0, 1)) == V0 and mips_values.written(3 << 26) == 31


def test_a_sign_shift_lined_up_with_a_quotient_s_shift_is_left_alone():
    def sra(amount):
        return V0 << 16 | V0 << 11 | amount << 6 | 3

    source = 'void f(void) {\nq = (h >> 1) - (x >> 0x1F);\n}'
    seen = twin_evidence.Statements(body(source, [sra(31)], {0: 0}), body('', [sra(1)]), {0: 2}, str)
    assert seen.shifts() == []


def test_a_call_in_the_last_slot_and_a_branch_past_the_end_are_read():
    # A target ends where its words end: the last instruction has no slot after it, and a branch may go further.
    end = SimpleNamespace(target=SimpleNamespace(words=[0, li(2, 1)]),
                          theirs=SimpleNamespace(defined={1: (2, ('int', 1))}, stores={}))
    assert twin_statements.Writer._set_to(end) == {1}
    code = 'void f(void) {\n}\n'
    past = SimpleNamespace(target=SimpleNamespace(words=[0, 0]), theirs=SimpleNamespace(stores={}), back={}, lines={},
                           code=code, span=(0, len(code)), _past=lambda n: False)
    assert twin_statements.Writer._spots(past, 9, 9) == [2]  # (at the end of the body)


def test_a_read_through_a_symbol_with_no_address_is_kept_apart_by_its_name():
    fit = SimpleNamespace(syms=SimpleNamespace(resolve=lambda name: None))
    load = ('load', 4, ('address', 'gUnknown', 0), 0)
    flow = SimpleNamespace(loads={0: ((4, True, False), load, 8)}, stores={})
    assert twin_adapt.Fit._through(fit, SimpleNamespace(refs={}, words=[]), flow) == {('read', 4, ('global', 'gUnknown', 0), 8): 1}
