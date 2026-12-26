"""A string copied by the built-in memcpy, with its text from the ROM (app/rodata_literal.py), on homemade functions."""
from types import SimpleNamespace

import pytest

from decompnet.app import local_experiments, prove_chain
from decompnet.app import rodata_literal as rl

SOURCE = """extern M2C_UNK D_80100000;

void f(void *arg0) {
    M2C_FIELD(arg0, s16 *, 8) = 1;
    M2C_FIELD(arg0, M2C_UNK *, 0xE) = M2C_UNALIGNED32(D_80100000);
}
"""
DATA = {'D_80100000': b'key\0junk'.hex()}
ASM = """/* 0 80000000 0 */  lui   $at, %hi(D_80100000)
/* 4 80000004 0 */  lwl   $v0, %lo(D_80100000)($at)
/* 8 80000008 0 */  lui   $at, %hi(D_80100000 + 0x3)
/* C 8000000C 0 */  lwr   $v0, %lo(D_80100000 + 0x3)($at)
"""


def child(source, data=DATA):
    made = rl.variants(source, 'f', data)
    return made[0][1] if made else None


@pytest.mark.parametrize('old, new', [
    ('M2C_FIELD(arg0, M2C_UNK *, 0xE) = M2C_UNALIGNED32(D_80100000)', '__builtin_memcpy((u8 *)arg0 + 0xe, "key", 4)'),
    ('*(Str4 *)(buf + 0x12) = *(Str4 *)D_80100000', '__builtin_memcpy((u8 *)(buf + 0x12), "key", 4)'),
    ('*(Str4 *)p = *(Str4 *)&D_80100000', '__builtin_memcpy((u8 *)p, "key", 4)'),
    ('p->name = M2C_UNALIGNED32(*&D_80100000)', '__builtin_memcpy((u8 *)&p->name, "key", 4)'),
])
def test_the_copy_is_a_memcpy_of_the_text(old, new):
    source = SOURCE.replace('M2C_FIELD(arg0, M2C_UNK *, 0xE) = M2C_UNALIGNED32(D_80100000)', old)
    assert f'    {new};\n' in child(source)


def test_words_that_follow_each_other_are_one_string():
    line = '    M2C_FIELD(arg0, M2C_UNK *, 0xE) = M2C_UNALIGNED32(D_80100000);\n'
    two = SOURCE.replace(line, '    M2C_FIELD(arg0, s32 *, 0xE) = M2C_UNALIGNED32(M2C_FIELD(&D_80100000, s32 *, 0));\n'
                               '    M2C_FIELD(arg0, s32 *, 0x12) = M2C_UNALIGNED32(M2C_FIELD(&D_80100000, s32 *, 4));\n')
    assert '__builtin_memcpy((u8 *)arg0 + 0xe, "a \\"b\\"", 8);' in child(two, {'D_80100000': b'a "b"\0\0\0'.hex()})
    assert child(two.replace('0x12)', '0x16)').replace('0x12,', '0x16,'), {'D_80100000': b'a "b"\0\0\0'.hex()}) is None


def test_what_is_no_literal_is_left_alone():
    assert child(SOURCE, {}) is None and child(SOURCE, None) is None
    assert child(SOURCE, {'D_80100000': '01020300'}) is None  # not text
    assert child(SOURCE, {'D_80100000': b'keyboard'.hex()}) is None  # the text goes on
    assert child(SOURCE, {'D_80100000': '00000000'}) is None
    assert child(SOURCE.replace('= 1;', '= D_80100000;')) is None  # a global read elsewhere too


def network(reader, toolchain='gcc-2.7.2-kmc'):
    return SimpleNamespace(is_rom=lambda proj: True, cfg=lambda proj: {'compiler': {'toolchain': toolchain, 'flags': ''}},
                           symbols=lambda pid: SimpleNamespace(resolve={'D_80100000': 0x80100000}.get), reader=lambda proj, fn: reader)


def test_the_text_is_read_from_the_functions_own_segment():
    fn, proj = {'name': 'f', 'asm': ASM, 'vram': 0x80000000, 'id': 1, 'unit': ''}, {'id': 1, 'arch': 'mips'}

    def reader(address, size):
        return b'key\0junk'[:size] if size <= 8 else None
    assert rl.read(network(reader), proj, fn) == DATA
    assert '"key"' in rl.measured(network(reader), proj, fn, SOURCE)[0][1]
    indexed = ASM.replace('/* 4 ', '/* 2 80000002 0 */  addu $at, $at, $v1\n/* 4 ')
    assert rl.read(network(reader), proj, {**fn, 'asm': indexed}) == {}  # an element of a table
    assert rl.read(network(reader, 'ido-5.3'), proj, fn) == {}
    assert rl.read(network(lambda *a: 1 / 0), proj, fn) == {}
    assert rl.read(SimpleNamespace(), proj, fn) == {}


def test_every_search_asks_for_it(monkeypatch):
    assert rl.FAMILY in local_experiments.FAMILIES
    monkeypatch.setattr('decompnet.app.draft_repairs.variants', lambda *a, **k: [])
    monkeypatch.setattr('decompnet.app.switch_tables.read', lambda *a: ())
    monkeypatch.setattr('decompnet.app.float_literal_words.read', lambda *a: {})
    monkeypatch.setattr('decompnet.app.draft_repairs.promoted_entry_repairs.scope', lambda *a: None)
    monkeypatch.setattr('decompnet.app.draft_repairs.capture_followup_repairs.callee_evidence', lambda *a: '')
    monkeypatch.setattr(rl, 'read', lambda *a: DATA)
    fn = {'name': 'f', 'unit': '', 'vram': 0, 'asm': '', 'meta': None}
    generate = prove_chain.generator(SimpleNamespace(_context=lambda *a: None), {'id': 1, 'arch': 'mips'}, fn, [])
    assert any(family == rl.FAMILY and '"key"' in made for family, made in generate(SOURCE))
