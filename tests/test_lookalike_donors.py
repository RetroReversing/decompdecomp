"""Matched look-alikes handed to the repair library as comment lines (app/lookalike_donors.py), on made-up code."""
import random
import struct

import pytest

from decompnet import arch
from decompnet.app import capture_followup_repairs, lookalike_donors
from tests.test_hosted import project

# made-up instruction classes: MIPS words by opcode, Thumb halves by their top bits
UNITS = {'mips': ('>I', [8 << 26, 9 << 26, 12 << 26, 13 << 26, 32 << 26, 35 << 26, 36 << 26, 40 << 26, 43 << 26, 4 << 26, 33, 36]),
         'arm': ('<H', [0x0000, 0x0800, 0x1C00, 0x2000, 0x2800, 0x3000, 0x4000, 0x4080, 0x6000, 0x6800, 0x7000, 0x7800, 0x8000, 0x8800])}


def code(kind, seed, count, operands=0):
    form, classes = UNITS[kind]
    pick, other = random.Random(seed), random.Random(operands)
    return b''.join(struct.pack(form, pick.choice(classes) | other.randrange(8) << (16 if kind == 'mips' else 0)) for _ in range(count))


def setup(tmp_path, kind, rows):
    net = project(tmp_path, functions=len(rows))
    with net.store.tx() as db:
        db.execute('UPDATE projects SET arch=?, big_endian=?', (kind, int(kind == 'mips')))
        for k, (target, source) in enumerate(rows):
            db.execute("UPDATE functions SET target=?, size=?, n_insns=?, status=?, matched_source=? WHERE name=?",
                       (target, len(target), len(target) // struct.calcsize(UNITS[kind][0]), 'matched' if source else 'open', source, f'f{k}'))
    return net, net.store.one("SELECT * FROM projects WHERE slug='game'"), net.store.one("SELECT * FROM functions WHERE name='f0'")


@pytest.mark.parametrize('kind', ['mips', 'arm'])
def test_a_function_the_open_one_contains_is_its_look_alike(tmp_path, kind):
    inner = code(kind, 1, 40, operands=7)
    whole = code(kind, 2, 25) + code(kind, 1, 40, operands=9) + code(kind, 3, 25)
    others = [(code(kind, 100 + k, 60), f'void f{k + 2}(void) {{}}') for k in range(8)]
    net, proj, fn = setup(tmp_path, kind, [(whole, None), (inner, '#define ON 1\nvoid f1(int *p)\n{\n    *p = ON;\n}'), *others])
    assert [name for name, _ in lookalike_donors.find(net.store, proj, fn)] == ['f1']
    evidence = capture_followup_repairs.callee_evidence(net, proj, fn, 'void f0(int *p) { }')
    assert evidence == '//| look-alike f1\n//| #define ON 1\n//| void f1(int *p)\n//| {\n//|     *p = ON;\n//| }'
    # a comment: the families that read the callees' C see no definition in it
    assert capture_followup_repairs.definitions(evidence) == {}


def test_a_match_made_later_is_found_and_a_reopened_one_is_not(tmp_path):
    whole = code('arm', 2, 25) + code('arm', 1, 40) + code('arm', 3, 25)
    net, proj, fn = setup(tmp_path, 'arm', [(whole, None), (code('arm', 1, 40, operands=3), None), (code('arm', 50, 60), 'void f2(void) {}')])
    assert lookalike_donors.find(net.store, proj, fn) == []
    with net.store.tx() as db:
        db.execute("UPDATE functions SET status='matched', matched_source='void f1(void) {}' WHERE name='f1'")
    assert lookalike_donors.find(net.store, proj, fn) == [('f1', 'void f1(void) {}')]
    with net.store.tx() as db:
        db.execute("UPDATE functions SET status='open', matched_source=NULL WHERE name='f1'")
    assert lookalike_donors.find(net.store, proj, fn) == []


def test_short_functions_and_processors_without_a_reader_have_none(tmp_path):
    net, proj, fn = setup(tmp_path, 'arm', [(code('arm', 1, 10), None), (code('arm', 1, 10), 'void f1(void) {}')])
    assert lookalike_donors.find(net.store, proj, fn) == []
    assert arch.get('x86').code_shape is None


def test_code_shapes_leave_operands_out():
    ppc = arch.get('ppc64').code_shape
    assert ppc(bytes.fromhex('7C632214 80640010'), True) == ppc(bytes.fromhex('7C852A14 80A60020'), True)
    assert ppc(bytes.fromhex('7C632214'), True) != ppc(bytes.fromhex('7C632050'), True)
    thumb = arch.get('arm').code_shape
    assert thumb(bytes.fromhex('8868'), False) == thumb(bytes.fromhex('D969'), False) != thumb(bytes.fromhex('8860'), False)
