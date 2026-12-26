"""The spilled locals declared in the order of the target's stack slots (app/spill_slots.py), on homemade functions."""
from types import SimpleNamespace

import pytest

from decompnet import toolchains
from decompnet.app import deep_permuter, local_experiments, prove_chain, spill_slots

NAMES = 'abcdehijkl'
CALLS = ''.join(f'    {name} = g({n}, {NAMES[n - 1] if n else "n"});\n' for n, name in enumerate(NAMES))
# (ten values live across a loop with calls: more than there are saved registers)
SOURCE = ('int g(int, int);\nint f(int n) {\n' + ''.join(f'    int {name};\n' for name in NAMES) + '    int m;\n' + CALLS
          + '    for (m = 0; m < n; m++) { g(m, a + c); }\n'
          + '    return a + b + c + d + e + h + i + j + k + l + g(a, b) + g(c, d) + g(e, h) + g(i, j) + g(k, l);\n}\n')
PLACES = {'a': 0x10, 'b': 0x14, 'd': 0x18}


def rows(*pairs):
    return [('s', f'lw $v0, {want:#x}($sp)', f'lw $v0, {got:#x}($sp)') for want, got in pairs]


def test_the_slots_come_from_the_rows_that_differ_only_in_the_slot():
    assert spill_slots.moved(rows((0x14, 0x10), (0x10, 0x14)) + [(' ', 'nop', 'nop'), ('r', 'addu $a0, $a1, $a2', 'addu $a0, $a2, $a1')]) \
        == {0x10: 0x14, 0x14: 0x10}
    assert spill_slots.moved([('i', 'sw $s1, 0x14($sp)', 'sw $s3, 0x1c($sp)'), ('i', 'sw $s3, 0x1c($sp)', 'sw $s1, 0x14($sp)')]) == {}
    assert spill_slots.moved(rows((0x14, 0x10), (0x18, 0x10))) == {}  # one slot can't become two
    assert spill_slots.moved(rows((0x14, 0x10), (0x14, 0x18))) == {}


def test_the_declarations_follow_the_targets_slots_and_no_other_moves():
    child = spill_slots.reorder(SOURCE, 'f', PLACES, {0x10: 0x18, 0x18: 0x10})
    assert [line.split()[1] for line in child.splitlines()[2:13]] == ['d;', 'b;', 'c;', 'a;', *(f'{n};' for n in 'ehijkl'), 'm;']
    assert spill_slots.reorder(SOURCE, 'f', PLACES, {}) is None
    grouped = SOURCE.replace('    int a;\n    int b;\n', '    int a, b;\n')
    assert spill_slots.reorder(grouped, 'f', PLACES, {0x10: 0x14, 0x14: 0x10}) is None  # (one line: nothing to move)


def test_a_name_declared_twice_has_no_place():
    text = ('f:\n\tsubu\t$sp,$sp,64\n\t.def\ta;\t.val\t-40;\t.scl\t1;\t.type\t0x4;\t.endef\n'
            '\t.def\tb;\t.val\t-36;\t.scl\t1;\t.type\t0x4;\t.endef\n\t.def\tb;\t.val\t-32;\t.scl\t1;\t.type\t0x4;\t.endef\n'
            '\t.def\tc;\t.val\t17;\t.scl\t4;\t.type\t0x4;\t.endef\n\t.end\tf\n')
    assert spill_slots.from_assembly(text, 'f') == {'a': 24}
    assert spill_slots.from_assembly(text, 'other') == {}


@pytest.mark.parametrize('toolchain', ['gcc-2.7.2-kmc', 'sn-n64-281'])
def test_the_compiler_says_which_local_owns_a_slot_and_its_order_moves_it(toolchain):
    if toolchains.get(toolchain) is None or not toolchains.installed(toolchain):
        pytest.skip(f'{toolchain} is not installed')
    profile = {'toolchain': toolchain, 'flags': ['-G0', '-mips3', '-O2']}
    places = spill_slots.owners(profile, '', SOURCE, 'f')
    assert len(places) >= 2
    first, second = sorted(places, key=places.get)[:2]
    swap = rows((places[second], places[first]), (places[first], places[second]))
    [(family, child)] = spill_slots.variants(SOURCE, 'f', '', profile, swap)
    assert family == spill_slots.FAMILY
    moved = spill_slots.owners(profile, '', child, 'f')
    assert (moved[first], moved[second]) == (places[second], places[first])
    assert spill_slots.variants(SOURCE, 'f', '', profile, swap, arch='arm') == []


def test_other_compilers_and_failures_offer_nothing(monkeypatch):
    swap = rows((0x14, 0x10), (0x10, 0x14))
    assert spill_slots.variants(SOURCE, 'f', '', {'toolchain': 'ido-7.1', 'flags': []}, swap) == []
    monkeypatch.setattr(spill_slots, 'owners', lambda *a: 1 / 0)
    assert spill_slots.variants(SOURCE, 'f', '', {'toolchain': 'gcc-2.7.2-kmc', 'flags': []}, swap) == []
    assert spill_slots.measured(SimpleNamespace(), {'arch': 'mips', 'id': 1}, {'name': 'f', 'vram': 0, 'unit': ''}, SOURCE) == []


def test_every_search_asks_for_it(monkeypatch):
    assert spill_slots.FAMILY in local_experiments.FAMILIES
    monkeypatch.setattr('decompnet.app.draft_repairs.variants', lambda *a, **k: [])
    monkeypatch.setattr('decompnet.app.switch_tables.read', lambda *a: ())
    monkeypatch.setattr('decompnet.app.float_literal_words.read', lambda *a: {})
    monkeypatch.setattr('decompnet.app.draft_repairs.promoted_entry_repairs.scope', lambda *a: None)
    monkeypatch.setattr('decompnet.app.draft_repairs.capture_followup_repairs.callee_evidence', lambda *a: '')
    monkeypatch.setattr(spill_slots, 'measured', lambda *a: [(spill_slots.FAMILY, 'child')])
    fn = {'name': 'f', 'unit': '', 'vram': 0, 'asm': '', 'meta': None}
    generate = prove_chain.generator(SimpleNamespace(_context=lambda *a: None), {'id': 1, 'arch': 'mips'}, fn, [])
    assert (spill_slots.FAMILY, 'child') in generate(SOURCE)

    monkeypatch.setattr(deep_permuter.repair_ranking, 'evidence', lambda *a: [])
    monkeypatch.setattr(spill_slots, 'proposals', lambda *a: [(spill_slots.FAMILY, 'child')])
    search = SimpleNamespace(net=None, log=lambda line: None, _first_better=lambda agent, proj, fn, source, found, best, fork: 7)
    saved = {'id': 1, 'name': 'f', 'best_source': SOURCE, 'best_score': 40, 'matched_source': None, 'seed': None, 'status': 'open'}
    assert deep_permuter.Search.spill_slots_pass(search, None, {}, saved, 40, None) == 7
    assert deep_permuter.Search.spill_slots_pass(search, None, {}, saved, 40, 'fork') == 40
