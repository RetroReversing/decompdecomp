"""The look-alike fit (app/twin_adapt.py) keeps the calls and stores the target makes."""
from types import SimpleNamespace

import pytest

from decompnet.app import twin_adapt, twin_unset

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


def test_a_turned_test_is_seen_through_other_numbers_and_added_statements():
    from decompnet.app.regional_edits import inverted
    before = 'if (f(x * 4) != 0) {\n    p->a = 0;\n} else {\n    p->a = 1;\n}'
    turned = before.replace('!= 0', '== 0')
    assert inverted(before, turned.replace('x * 4', 'x * 2'))
    assert inverted(before, turned.replace('{\n    p->a = 0;', '{\n    p->b = 0;\n    p->a = 0;'))
    assert not inverted(before, 'if (f(x * 2) == 0) {\n    p->a = 1;\n} else {\n    p->a = 0;\n}')  # (the arms went with it)


def test_numbers_exchanged_between_arms_that_hold_more_than_them():
    from decompnet.app.regional_edits import inverted
    before = 'if (a != 1) {\n    if (a < 2) {\n        v = *(p + 0);\n    } else {\n        v = *(p + 8);\n    }\n} else {\n    v = *(p + 4);\n}'
    assert inverted(before, before.replace('p + 8', 'p + Z').replace('p + 4', 'p + 8').replace('p + Z', 'p + 4'))
    assert not inverted(before, before.replace('p + 8', 'p + 12'))


def _lui(rt, value):
    return 15 << 26 | rt << 16 | value


def test_what_neither_the_target_nor_the_first_source_has_is_refused():
    """A shift amount, a number, an operation, a global or a stored constant that nothing read from the function."""
    from collections import Counter

    from decompnet.app import twin_adapt, twin_evidence
    sll = lambda sa: 2 << 16 | 2 << 11 | sa << 6  # noqa: E731
    li = lambda rt, v: 9 << 26 | rt << 16 | v  # noqa: E731
    sw = 43 << 26 | 6 << 21 | 2 << 16 | 8
    fit = twin_adapt.Fit.__new__(twin_adapt.Fit)
    fit.fn, fit.flow = {'name': 'f', 'vram': 0x80000000}, None
    fit.syms = type('S', (), {'resolve': staticmethod({'D': 0x80010000, 'E': 0x80020000}.get)})()
    load = lambda name: {0: (twin_evidence.LO16, name, 0)}  # noqa: E731
    fit.target = twin_evidence.Body('', [35 << 26 | 2 << 16, sll(2), li(2, 5), sw], load(0x80010000))
    body = lambda words, name='D': twin_evidence.Body('', words, load(name))  # noqa: E731
    same = fit.target.words
    fit.had = Counter()
    assert not fit.invents(body(same))
    assert fit.invents(body([same[0], sll(1), *same[2:]]))
    assert fit.invents(body([*same[:2], li(2, 7), sw]))
    assert fit.invents(body(same, 'E'))
    assert fit.invents(body([*same, 2 << 21 | 2 << 16 | 2 << 11 | 38]))  # xor
    fit.had = fit._written(body([same[0], sll(1), *same[2:]]))  # (the C the fit began from may keep what it had)
    assert not fit.invents(body([same[0], sll(1), *same[2:]]))


def test_a_constant_the_target_loads_is_not_dropped_because_another_path_sets_its_local():
    """`else { v = 0x8521; }` went from a draft: built as `addiu` for an `s16` local, the target's is `ori`."""
    from decompnet.app import twin_adapt, twin_evidence
    addiu = lambda v: 9 << 26 | 2 << 16 | v  # noqa: E731
    ori = lambda v: 13 << 26 | 2 << 16 | v  # noqa: E731
    fit = twin_adapt.Fit.__new__(twin_adapt.Fit)
    fit.fn, fit.flow = {'name': 'f', 'vram': 0x80000000}, None
    fit.syms = type('S', (), {'resolve': staticmethod({}.get)})()
    fit.target = twin_evidence.Body('', [ori(0x8100), ori(0x8521)], {})
    start = twin_evidence.Body('', [addiu(0x8100), addiu(0x8521)], {})
    fit.had = fit._written(start)
    assert fit.dropped(twin_evidence.Body('', [addiu(0x8100)], {}))
    assert not fit.dropped(start)
    assert not fit.dropped(fit.target) and not fit.invents(fit.target)  # (`ori` where the draft had `addiu`: the retyped local)


def test_a_number_of_the_other_sign_turns_the_operator():
    from decompnet.app import twin_evidence
    addiu = lambda v: 9 << 26 | 16 << 21 | 4 << 16 | v & 0xffff  # noqa: E731
    target = twin_evidence.Body('', [addiu(0x88)], {})
    body = twin_evidence.Body('void f(char *p) {\n    g(p - 0x554);\n}', [addiu(-0x554)], {}, pairs={0: 0})

    def compile_(source):
        value = int(source.split('p - ')[1].split(')')[0], 0)
        return twin_evidence.Body(source, [addiu(-value)], {})

    assert 'g(p + 0x88)' in twin_evidence.numbers(body, target, compile_)


def test_a_subscript_after_a_members_offset_is_read_from_the_address():
    """`tc[1]` of a `u16` at offset 8 builds 0xA, the target 8: the subscript is 0, though the numbers differ by 2."""
    from decompnet.app import twin_evidence
    addiu = lambda v: 9 << 26 | 8 << 21 | 3 << 16 | v  # noqa: E731
    target = twin_evidence.Body('', [addiu(8)], {})
    body = twin_evidence.Body('void f(V *v) {\n    g(&v->tc[1]);\n}', [addiu(10)], {}, pairs={0: 0})

    def compile_(source):
        index = int(source.split('tc[')[1].split(']')[0], 0)
        return twin_evidence.Body(source, [addiu(8 + 2 * index)], {})

    assert 'g(&v->tc[0])' in twin_evidence.numbers(body, target, compile_)


def test_a_far_closer_look_alike_that_lost_a_call_is_not_saved(monkeypatch):
    """However much closer it scores (1284 -> 634 was saved once): only an exact one may lack what the saved best makes."""
    from contextlib import nullcontext

    from decompnet.app import twin_fit_autopilot
    recorded, now = [], {'status': 'open', 'best_score': 1000, 'best_source': 'best'}
    net = SimpleNamespace(
        _compile=lambda *_: SimpleNamespace(ok=True, obj=b''), _target_obj=lambda *_: b'',
        project_store=lambda _: SimpleNamespace(one=lambda *_: now),
        _record=lambda fn, agent, score, *_, **kw: recorded.append((score, kw['matched'])))
    monkeypatch.setattr(twin_fit_autopilot, 'repair_trial', lambda _: nullcontext())
    monkeypatch.setattr(twin_fit_autopilot.scoring, 'diff', lambda *_: SimpleNamespace(score=100, bytes_match=False))

    def save(lost, exact=False):
        net._evaluate = lambda *_: (b'', exact, None)
        monkeypatch.setattr(twin_fit_autopilot, '_loses', lambda *_: lost)
        twin_fit_autopilot._save(net, None, {'id': 1, 'arch': 'mips'}, {'id': 1}, {'header': '', 'version': 1}, 'c', None)
        return [recorded.pop() for _ in list(recorded)]

    assert save(lost=True) == []
    assert save(lost=False) == [(100, False)]
    assert save(lost=True, exact=True) == [(0, True)]


def test_a_turned_test_whose_arms_only_changed_their_symbols_is_not_taken():
    """The fit turned a switch's test and rotated the callbacks the arms store: each arm ran for the wrong case."""
    from decompnet.app.regional_edits import inverted
    before = 'if (x >= 2) {\n    if (x != 2) {\n        cb = 0;\n    } else {\n        cb = &func_80000030;\n    }\n' \
             '} else {\n    cb = &func_80000010;\n}'
    after = before.replace('x >= 2', 'x < 2').replace('&func_80000030', '&func_80000020')
    assert inverted(before, after)
    pair = 'if (x == 2) {\n    cb = &func_80000010;\n} else {\n    cb = &func_80000020;\n}'
    assert inverted(pair, pair.replace('==', '!='))
    exchanged = 'if (x != 2) {\n    cb = &func_80000020;\n} else {\n    cb = &func_80000010;\n}'
    assert not inverted(pair, exchanged)  # (the arms went with the test)
    assert inverted(pair, pair.replace('80000010', 'A').replace('80000020', '80000010').replace('A', '80000020'))


def test_a_number_the_target_adds_is_not_taken_away():
    """A loop's end lost its `+ 0x140` to the 0 of a load lined up with it: closer, and another program."""
    from collections import Counter

    from decompnet.app import twin_evidence
    addiu = lambda v: 9 << 26 | 7 << 21 | 9 << 16 | v  # noqa: E731  (addiu $t1, $a3, v)
    lw = lambda v: 35 << 26 | 7 << 21 | 2 << 16 | v  # noqa: E731
    held = twin_adapt.Fit.__new__(twin_adapt.Fit)
    held.fn, held.flow, held.syms = {'name': 'f', 'vram': 0x80000000}, None, SimpleNamespace(resolve=NAMES.get)
    held.target = twin_evidence.Body('', [addiu(0x140), lw(0)], {})
    start = twin_evidence.Body('', [addiu(0x140), lw(0x140)], {})
    held.floor_source, held.floor, held.steps = '', Counter(), frozenset()
    held.had = held._written(start)
    assert not held._keeps(twin_evidence.Body('', [lw(0)], {}, exact=False))
    assert held._keeps(twin_evidence.Body('', [addiu(0x140), lw(0)], {}, exact=False))  # (the load's offset may change)


def moved(stored_at_a, stored_at_b, names=True):
    """`A = <first global>; B = <second global>;`: two loads, then the two stores, as a compiled body (names) or a target."""
    lbu, sb = (0x90020000, 0x90030000), (0xa0220000, 0xa0230000)  # lbu $v0 / $v1; sb $v0 / $v1
    lui = 0x3c010000
    used = [(0, stored_at_a), (2, stored_at_b)]
    words = [0x3c020000, lbu[0] | 2 << 21 | 2 << 16, 0x3c030000, lbu[1] | 3 << 21 | 3 << 16, lui, sb[0], lui, sb[1]]
    named = dict(used and [(i + k, (5 if k == 0 else 6, x, 0)) for i, x in used for k in (0, 1)])
    named.update({4 + 2 * n + k: (5 if k == 0 else 6, place, 0) for n, place in enumerate(('A', 'B')) for k in (0, 1)})
    if not names:
        named = {i: (kind, ADDRESSES[symbol], addend) for i, (kind, symbol, addend) in named.items()}
    return body(*words, refs=named)


ADDRESSES = {'A': 0x80020000, 'B': 0x80020004, 'X': 0x80020010, 'Y': 0x80020014, 'Z': 0x80020018}


def test_two_globals_loaded_out_of_order_are_not_exchanged():
    """The alignment pairs the loads by their order, and renaming both put each value where the other's goes: closer by the
    score, and another program."""
    held = fit(moved('X', 'Y', names=False))
    held.syms = SimpleNamespace(resolve=ADDRESSES.get)
    right, swapped = moved('X', 'Y'), moved('Y', 'X')
    assert not held.misplaced(right, right)
    assert held.misplaced(swapped, right)  # (the saved C had them in place)
    assert held.misplaced(swapped, None) and held.misplaced(swapped, moved('Z', 'Z'))  # (crossed whatever came before)
    assert not held.misplaced(moved('Z', 'Y'), moved('Z', 'Z'))  # (one put right, one still another global)
    assert held.lost(swapped, right)
    held.floor, held.floor_body = held._effects(right), right
    assert held._keeps(right) and not held._keeps(swapped)


def li(register, value):
    return 0x24000000 | register << 16 | value


def beq(a, b, forward):
    return 0x10000000 | a << 21 | b << 16 | forward


def refused(held, start, other):
    """Whether the fit, having begun from `start`, would not take `other`."""
    held.floor, held.floor_body = held._effects(start), start
    assert held._keeps(start)
    return not held._keeps(other)


def cases(first, second, calls=('play', 'stop')):
    """`if (x == first) <calls[0]>(); if (x == second) <calls[1]>();`, each equality branching to its call."""
    words = (li(2, first), beq(4, 2, 5), NOP, li(2, second), beq(4, 2, 5), NOP, 0x03e00008, NOP, JAL, NOP, 0x03e00008, NOP,
             JAL, NOP)
    named = {8: (4, calls[0], 0), 12: (4, calls[1], 0)}
    return body(*words[:3], *words[3:], refs=named)


def test_a_case_keeps_the_number_it_tests():
    """A switch arm took another arm's constant and was never reached: every call stayed, and it scored closer."""
    held = fit(cases(5, 7, (PLAY, STOP)))
    assert refused(held, cases(5, 7), cases(5, 5))
    assert refused(held, cases(5, 7), cases(7, 7))
    assert refused(held, cases(5, 7), cases(7, 5))  # (the two exchanged: each number still tested, the wrong arm taken)
    assert not refused(held, cases(5, 9), cases(5, 7))  # (a number only the look-alike had can change)


def through(name, offset=8):
    """`P->member;`: the pointer is a global's value."""
    words = 0x3c020000, 0x8c420000, 0x8c440000 | offset
    return body(*words, refs={0: (5, name, 0), 1: (6, name, 0)})


def test_a_member_keeps_the_pointer_it_is_read_through():
    """`path->m8` became `camera->m8`, another object's member of the same number, and scored closer."""
    held = fit(through(NAMES['D']))
    held.syms = SimpleNamespace(resolve={**NAMES, 'E': 0x80010040}.get)
    assert refused(held, through('D'), through('E'))
    assert refused(held, through('D'), through('D', 12))
    assert not refused(held, through('E'), through('D'))  # (put right)


def passed(offset):
    """`play(p->member);` with a pointer that has no spelling."""
    return body(0x8e040000 | offset, JAL, NOP, refs={1: (4, 'play', 0)})


def test_a_member_passed_through_an_unknown_pointer_is_still_that_member():
    held = fit(body(0x8e040004, JAL, NOP, refs={1: (4, PLAY, 0)}))
    assert held.misplaced(passed(0), passed(4)) and not held.misplaced(passed(4), passed(0))


@pytest.mark.parametrize('use, lost', [('g(*(int *) ((char *) &t + 0x0));', True), ('v = *(u8 *) ((char *) &t + 4);', True),
                                       ('*(int *) ((char *) &t + 0x0) = v; g(t);', False), ('g(&t); g(t);', False)])
def test_reading_the_frame_through_an_address_does_not_set_a_local(use, lost):
    """A statement written from the target read the local this way, and dropping the local's assignment passed."""
    assert (('t',) in twin_unset.unset('void f(void) {\n    int t;\n    int v = 0;\n    ' + use + '\n}', 'f')) is lost


def test_a_loop_test_is_not_turned_round():
    """A trimming loop's `!= 0` turned to `== 0` scored 190 better and ran while the character was not a blank."""
    from decompnet.app.regional_edits import inverted
    before = 'do {\n    p -= 1;\n    c = *p;\n} while (((c == 0x20) || (c == 0)) != 0);'
    assert inverted(before, before.replace('!= 0);', '== 0);'))
    assert inverted('while (i < n) { i++; }', 'while (i >= n) { i++; }')
    assert inverted('for (i = 0; i < n; i++) { f(i); }', 'for (i = 0; i >= n; i++) { f(i); }')
    assert not inverted(before, before.replace('c = *p;', 'c = p[0];'))
    assert not inverted('while (i < n) { i++; }', 'while (i != n) { i++; }')
    assert not inverted('while (i < n) {} while (i >= n) {}', 'while (i >= n) {} while (i < n) {}')


def test_a_call_stays_under_the_label_two_cases_share():
    from decompnet.app.regional_edits import emptied_label
    before = ('switch (x) {\ncase 31:\n    p->a = 0x15;\nshared:\n    reset(p, 3);\n    break;\n'
              'case 30:\n    d = 1;\n    goto shared;\n}\n')
    moved = before.replace('    reset(p, 3);\n', '').replace('    goto shared;', '    reset(p, 3);\n    goto shared;')
    assert emptied_label(before, moved)
    assert not emptied_label(before, before.replace('reset(p, 3)', 'reset(p, mode)'))
    # written out in both cases, the label is gone and nothing jumps to it
    assert not emptied_label(before, before.replace('shared:\n', '').replace('goto shared;', 'reset(p, 3);\n    break;'))


NESTED = '''if (p != NULL) {
    if (p != NULL) {
        if (*p != 0) {
            goto again;
        }
    } else {
again:
        f(&D_80010000, 0x55);
    }
}'''


def test_two_ifs_on_one_test_are_not_each_others_arms():
    """One nested `if` was read as the other with its arms moved: a source came out "inverted" from itself, nothing the fit
    built was kept, and it ended with no closest source at all."""
    from decompnet.app.regional_edits import inverted
    assert not inverted(NESTED, NESTED)
    assert not inverted(NESTED, NESTED.replace('0x55', '0x56'))
    pair = 'if (x != 0) {\n    v = 1;\n} else {\n    v = 2;\n}\nif (x != 0) {\n    v = 2;\n} else {\n    v = 1;\n}\n'
    swapped = pair.replace('1', 'A').replace('2', '1').replace('A', '2')
    assert inverted(pair, swapped)  # (each still exchanged its arms, though both pairs of arms stand somewhere)
    assert inverted(pair, pair + 'if (x != 0) {\n    v = 3;\n}\n') is False
    assert inverted(pair, pair.replace('v = 1;\n} else {\n    v = 2;', 'v = 2;\n} else {\n    v = 1;', 1))


@pytest.mark.parametrize('kept', [False, True])
def test_a_build_with_g_is_taken_up_when_nothing_was_closest_yet(kept):
    """No source had passed `_keeps`, so there was no closest to beat, and the fit of that function ended in an error."""
    held = twin_adapt.Fit.__new__(twin_adapt.Fit)
    held.proj, held.debug, held.other, held.with_g, held.settings, held.log = 'plain', 'debug', None, {'flags': ['-g']}, None, []
    held.best, held.closest = SimpleNamespace(source='a', score=40), None
    closer = SimpleNamespace(source='a', score=30)
    held.build, held._keeps = lambda source: closer, lambda body: kept
    assert held._debugged()
    assert held.best is closer and held.closest is (closer if kept else None) and held.proj == 'debug'
