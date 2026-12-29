"""The look-alike fit (app/twin_adapt.py) keeps the calls and stores the target makes."""
from types import SimpleNamespace

from decompnet.app import twin_adapt

PLAY, STOP = 0x80001000, 0x80002000
NAMES = {'play': PLAY, 'stop': STOP, 'D': 0x80010000}
JAL, NOP = 0x0c000000, 0
LUI, SW, SW_V1 = 0x3c010000, 0xac200000, 0xac620000  # lui $at; sw $zero,lo($at); sw $v0,($v1)


def fit(target):
    out = twin_adapt.Fit.__new__(twin_adapt.Fit)
    out.fn, out.syms = {'name': 'f'}, SimpleNamespace(resolve=NAMES.get)
    out.target = target
    return out


def body(*words, refs=None, exact=False):
    return SimpleNamespace(words=list(words), refs=refs or {}, exact=exact)


def calls(*names):
    """A body that calls these, a name as a compiled object has it and an address as the target does."""
    return body(*[w for _ in names for w in (JAL, NOP)], refs={2 * i: (4, name, 0) for i, name in enumerate(names)})


STORED = body(LUI, SW, refs={0: (5, 'D', 0), 1: (6, 'D', 0)})


def test_a_source_that_lost_a_store_the_target_makes_is_not_taken():
    """The line's instructions lined up with none (the store sat in a call's delay slot) and dropping it scored closer."""
    held = fit(body(LUI, SW, refs={0: (5, NAMES['D'], 0), 1: (6, NAMES['D'], 0)}))
    assert held._keeps(body(NOP))  # (nothing to keep yet)
    held.floor = held._effects(STORED)
    assert held._keeps(STORED) and not held._keeps(body(NOP)) and held._keeps(body(NOP, exact=True))


def test_calls_are_kept_by_callee_and_an_extra_one_can_go():
    held = fit(calls(PLAY, STOP))
    assert held.lost(calls('play', 'play'), calls('play', 'stop'))
    assert not held.lost(calls('play', 'stop'), calls('play', 'play', 'stop'))  # (the second play was never the target's)
    assert not held.lost(calls('play'), calls('play'))  # (the one before lacked stop too)


def test_a_source_that_dropped_an_if_the_target_makes_is_not_taken():
    """Removing `if (x <= limit)` around two writes keeps every store and was closer by the score."""
    bc1f, b = 0x45000002, 0x10000002
    held = fit(body(bc1f, NOP, LUI, SW, refs={2: (5, NAMES['D'], 0), 3: (6, NAMES['D'], 0)}))
    guarded = body(bc1f, NOP, LUI, SW, refs={2: (5, 'D', 0), 3: (6, 'D', 0)})
    held.floor = held._effects(guarded)
    assert held._keeps(guarded) and not held._keeps(body(b, NOP, LUI, SW, refs={2: (5, 'D', 0), 3: (6, 'D', 0)}))


def test_a_turned_test_with_the_arms_left_in_place_is_not_taken():
    """The target's `bnel` lays the arms out the other way round: turning the test alone came closer."""
    from decompnet.app.regional_edits import inverted
    before = 'if (D != 0) {\n    v = a - b;\n} else {\n    v = a + b;\n}'
    assert inverted(before, before.replace('!=', '=='))
    assert inverted(before, before.replace('(D != 0)', '(!(D != 0))'))
    assert not inverted(before, 'if (D == 0) {\n    v = a + b;\n} else {\n    v = a - b;\n}')  # (the arms went with it)
    assert not inverted(before, before.replace('a - b', 'a - c'))
    two = 'if (x == 2) {\n    v = 0x808080;\n} else {\n    v = 0xFFFFFF;\n}'
    assert inverted(two, two.replace('0x808080', 'A').replace('0xFFFFFF', '0x808080').replace('A', '0xFFFFFF'))
    assert not inverted(two, two.replace('0x808080', '0x707070'))  # (another value is no exchange)
    held = fit(body(NOP))
    held.floor = held._effects(body(NOP))
    held.floor_source = before
    other = body(NOP)
    other.source = before.replace('!=', '==')
    assert not held._keeps(other)


def test_a_number_is_taken_only_from_an_instruction_used_the_same_way():
    """An alignment paired an offset's `addiu` with the `li` of another call's argument, and the offset took its value."""
    from decompnet.app.regional_edits import _used
    from decompnet.app.twin_evidence import _same_use
    offset, argument = 0x24450104, 0x24040233  # addiu $a1, $v0, 0x104; addiu $a0, $zero, 0x233
    assert not _same_use(offset, argument)
    assert _same_use(offset, 0x24650108)  # addiu $a1, $v1, 0x108
    assert not _same_use(0x24040001, 0x24050002)  # li $a0 is not li $a1
    assert _same_use(0x24020001, 0x24030002)  # li $v0 and li $v1: allocation's pick
    assert _used('addiu $a1, $v0, 0x104') != _used('li $a0, 0x233')
    assert _used('addiu $a1, $v0, 0x104') == _used('addiu $a1, $v1, 0x108')
