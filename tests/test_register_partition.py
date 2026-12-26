"""The locals the target keeps in one register written as one local (app/register_partition.py), on homemade functions."""
from types import SimpleNamespace

import pytest

from decompnet import project, toolchains
from decompnet.app import local_experiments, prove_chain
from decompnet.app import register_partition as rp

SOURCE = """int use(int);
int f(int n) {
    int total;
    int first;
    int second;
    short third;
    int note;

    total = 0;
    first = use(1);
    total += first * n;
    second = use(2);
    total += second * n;
    third = use(3);
    total += third;
    note = n;
    use(note);
    return total;
}
"""
# n 72, total 73, first 74, second 75, third 76 (`note`, 77, was combined away); first and second are never live together
LREG = """(insn 4 2 5 (set (reg/v:SI 72)
        (reg:SI 4 a0)) 1 {movsi_internal2} (nil)
    (nil))

(insn 10 9 11 (set (reg/v:SI 74)
        (reg:SI 2 v0)) 1 {movsi_internal2} (nil)
    (nil))

(insn 12 11 13 (set (reg/v:SI 73)
        (plus:SI (reg/v:SI 73)
            (reg/v:SI 74))) 3 {addsi3_internal} (nil)
    (nil))

(insn 20 19 21 (set (reg/v:SI 75)
        (reg:SI 2 v0)) 1 {movsi_internal2} (nil)
    (nil))

(insn 30 29 31 (set (reg/v:HI 76)
        (reg:HI 2 v0)) 1 {movhi_internal2} (nil)
    (nil))
"""
GREG = """;; 5 regs to allocate: 73 72 74 75 76
;; 72 conflicts: 72 73 74 75
;; 73 conflicts: 72 73 74 75 76
;; 74 conflicts: 72 73 74
;; 75 conflicts: 72 73 75
;; 76 conflicts: 73 76

;; Register dispositions:
72 in 16  73 in 17  74 in 5  75 in 6  76 in 7
"""
ASM = "f:\n\tmove\t$5,$2\t\t# 10\tmovsi\n\taddu\t$17,$17,$5\t\t# 12\taddsi3\n\tmove\t$6,$2\t\t# 20\tmovsi\n\tmove\t$7,$2\t\t# 30\tmovhi\n\t.end\tf\n"
ROWS = [('r', 'move $v1, $v0', 'move $a1, $v0'), ('r', 'addu $s1, $s1, $v1', 'addu $s1, $s1, $a1'),
        ('r', 'move $v1, $v0', 'move $a2, $v0'), ('r', 'move $v1, $v0', 'move $a3, $v0')]


def test_locals_of_one_type_in_one_target_register_become_one():
    made = [child for family, child in rp.children(SOURCE, 'f', ROWS, ASM, LREG, GREG) if family == rp.FAMILY]
    assert any('int second;' not in one and 'first = use(2);' in one and 'total += first * n;' in one and 'int note;' in one for one in made)
    # a local with no value of its own is tried with the group too, and the short never is
    assert any('int second;' not in one and 'int note;' not in one and 'use(first);' in one for one in made)
    assert all('short third;' in one and 'int total;' in one for one in made)


def test_values_live_together_stay_apart():
    together = GREG.replace(';; 74 conflicts: 72 73 74', ';; 74 conflicts: 72 73 74 75')
    assert all('int second;' in child for _, child in rp.children(SOURCE, 'f', ROWS, ASM, LREG, together))


def test_registers_already_right_offer_nothing():
    same = [(' ', ours, ours) for _, _, ours in ROWS]
    assert rp.children(SOURCE, 'f', same, ASM, LREG, GREG) == []
    assert not rp.eligible(same) and rp.eligible(ROWS)
    assert not rp.eligible([*ROWS, *[('i', '', 'nop')] * 9])  # other instructions: something else is wrong first


def test_a_value_is_named_by_its_place_among_the_declarations():
    locals_ = rp.declared(SOURCE, (SOURCE.index('int f('), len(SOURCE)))
    assert [one[0] for one in locals_] == ['total', 'first', 'second', 'third', 'note']
    variables = {72: 'SI', 73: 'SI', 74: 'SI', 75: 'SI', 76: 'HI'}
    assert rp.names(locals_, variables, rp.after_parameters(LREG, 1)) == {73: 'total', 74: 'first', 75: 'second', 76: 'third'}
    assert rp.names(locals_[:3], {72: 'SI', 73: 'SI', 74: 'SI', 75: 'SI', 76: 'SI'}) == {}  # two places fit


@pytest.mark.parametrize('toolchain', ['gcc-2.7.2-kmc', 'sn-n64-281'])
def test_the_real_compilers_dumps_name_the_locals(toolchain):
    if toolchains.get(toolchain) is None or not toolchains.installed(toolchain):
        pytest.skip(f'{toolchain} is not installed')
    profile = {'toolchain': toolchain, 'flags': ['-G0', '-mips3', '-O2']}
    found = rp.dumps(project.compiler_config('.', {'compiler': profile}), '', SOURCE)
    insns, disposition, _, variables = rp.parse(*found[1:])
    # each line of the assembly names its insn, so rows equal to it vote for the registers it has
    code = [line.split('#')[0].strip().replace('\t', ' ') for line in found[0].splitlines() if '#' in line and line.startswith('\t')]
    votes = rp.role_votes(found[0], insns, disposition, [(' ', line, line) for line in code], 'f')
    assert votes and all(rp.NAMES[disposition[value]] == counts.most_common(1)[0][0] for value, counts in votes.items())
    locals_ = rp.declared(SOURCE, (SOURCE.index('int f('), len(SOURCE)))
    named = rp.names(locals_, variables, rp.after_parameters(found[1], 1))
    assert {'total', 'third'} <= set(named.values())
    assert all(variables[value] == ('HI' if name == 'third' else 'SI') for value, name in named.items())


def test_every_search_asks_for_it(monkeypatch):
    assert rp.FAMILY in local_experiments.FAMILIES
    monkeypatch.setattr('decompnet.app.draft_repairs.variants', lambda *a, **k: [])
    monkeypatch.setattr('decompnet.app.switch_tables.read', lambda *a: ())
    monkeypatch.setattr('decompnet.app.float_literal_words.read', lambda *a: {})
    monkeypatch.setattr('decompnet.app.draft_repairs.promoted_entry_repairs.scope', lambda *a: None)
    monkeypatch.setattr('decompnet.app.draft_repairs.capture_followup_repairs.callee_evidence', lambda *a: '')
    monkeypatch.setattr(rp, 'measured', lambda *a: [(rp.FAMILY, 'child')])
    fn = {'name': 'f', 'unit': '', 'vram': 0, 'asm': '', 'meta': None}
    generate = prove_chain.generator(SimpleNamespace(_context=lambda *a: None), {'id': 1, 'arch': 'mips'}, fn, [])
    assert (rp.FAMILY, 'child') in generate(SOURCE)


def test_other_compilers_and_failures_offer_nothing():
    assert rp.variants(SOURCE, 'f', '', {'toolchain': 'ido-7.1', 'flags': []}, ROWS) == []
    assert rp.variants(SOURCE, 'f', '', {'toolchain': 'gcc-2.7.2-kmc', 'flags': []}, ROWS, arch='arm') == []
    assert rp.measured(SimpleNamespace(), {'arch': 'mips', 'id': 1}, {'name': 'f', 'vram': 0, 'unit': ''}, SOURCE) == []
