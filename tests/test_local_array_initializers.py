"""A local array's initializer with its values from the ROM (app/local_array_initializers.py), on homemade functions."""
import struct
from types import SimpleNamespace

from decompnet.app import local_array_initializers as lai
from decompnet.app import local_experiments, prove_chain

DRAFT = """s32 speed_of(s32 which) {
    s16 out;
    M2C_UNK sp4;

    M2C_FIELD(&sp4, s32 *, 0) = (s32) M2C_FIELD(D_80100000, s32 *, 0);
    M2C_FIELD(&sp4, u16 *, 4) = D_80100004;
    out = *(s16 *) ((u8 *) &sp4 + (which * 2));
    return out;
}
"""
DATA = {'D_80100000': [0x80100000, struct.pack('>4h', 7, 0, -30, 99).hex()]}
IDO = """glabel speed_of
/* 0 80000000 0 */  lui   $t6, %hi(D_80100000)
/* 0 80000004 0 */  addiu $t6, $t6, %lo(D_80100000)
/* 0 80000008 0 */  lw    $at, ($t6)
/* 0 8000000C 0 */  addiu $t7, $sp, 4
/* 0 80000010 0 */  sw    $at, ($t7)
/* 0 80000014 0 */  lhu   $at, 4($t6)
/* 0 80000018 0 */  sh    $at, 4($t7)
"""


def child(source, data, **kwargs):
    made = lai.variants(source, 'speed_of', data, **kwargs)
    return made[0][1] if made else None


def test_the_copy_becomes_the_declaration_with_the_roms_values():
    made = child(DRAFT, DATA)
    assert '    s16 sp4[3] = { 7, 0, -30 };\n' in made and 'out = sp4[which];' in made
    assert 'D_8010' not in made and 'M2C_UNK sp4' not in made
    little = {'D_80100000': [0x80100000, struct.pack('<3h', 7, 0, -30).hex()]}
    assert 's16 sp4[3] = { 7, 0, -30 };' in child(DRAFT, little, big=False)


def test_words_in_locals_of_their_own_are_one_array_typed_by_its_values():
    source = """void speed_of(void) {
    s32 sp28;
    s32 sp24;
    s32 sp20;

    sp20 = M2C_FIELD(&gAxis, s32 *, 0);
    sp24 = M2C_FIELD(&gAxis, s32 *, 4);
    sp28 = M2C_FIELD(&gAxis, s32 *, 8);
    use(&sp20, sp28);
}
"""
    assert 'f32 sp20[3] = { 0.0f, 0.0f, 24.0f };' in child(source, {'gAxis': [0x80100000, struct.pack('>3f', 0, 0, 24).hex()]})
    made = child(source, {'gAxis': [0x80100000, struct.pack('>3i', 5, 6, 11).hex()]})
    assert 's32 sp20[3] = { 5, 6, 11 };' in made and 'use(sp20, sp20[2]);' in made and 's32 sp28;' not in made
    assert 'char sp20[12] = "Can\'t open";' in child(source, {'gAxis': [0x80100000, b"Can't open\0\0".hex()]})


def test_data_the_function_uses_otherwise_and_bytes_not_read_offer_nothing():
    assert child(DRAFT.replace('return out;', 'return out + D_80100004;'), DATA) is None  # a variable, not the values' copy
    assert child(DRAFT, {}) is None and child(DRAFT, None) is None
    assert child(DRAFT, {'D_80100000': [0x80100000, '0007']}) is None  # the ROM ends inside it
    late = DRAFT.replace('    M2C_FIELD(&sp4, s32 *, 0) =', '    use(which);\n    M2C_FIELD(&sp4, s32 *, 0) =')
    assert child(late, DATA) is None  # an initializer comes before the first statement


def test_a_blocks_own_array_is_read_by_nothing_outside_it():
    source = """void speed_of(s32 which) {
    s32 sp24;
    s32 sp20;

    if (which != 0) {
        sp20 = M2C_FIELD(&gPair, s32 *, 0);
        sp24 = M2C_FIELD(&gPair, s32 *, 4);
        use(&sp20);
    }
}
"""
    data = {'gPair': [0x80100000, struct.pack('>2i', 5, 6).hex()]}
    assert '        s32 sp20[2] = { 5, 6 };\n        use(sp20);' in child(source, data)
    assert child(source.replace('    }\n}', '    }\n    use(&sp20);\n}'), data) is None


def test_only_idos_own_copy_counts():
    assert lai.copied_by_ido(IDO, 'D_80100000')
    assert not lai.copied_by_ido(IDO.replace('lw    $at, ($t6)', 'lwc1  $f4, ($t6)'), 'D_80100000')  # members, one by one
    assert not lai.copied_by_ido(IDO.replace('$at, 4($t6)', '$v1, 4($t6)'), 'D_80100000')  # GCC's block move
    batch = '\n'.join(['addiu $t3, $v0, %lo(gAxis)', 'lw $t0, 0($t3)', 'lw $t1, 4($t3)', 'lw $t2, 8($t3)', 'sw $t0, 0x28($sp)'])
    assert not lai.copied_by_ido(batch, 'gAxis')  # three loads before a store: GCC again
    assert not lai.copied_by_ido(IDO, 'gOther')


def network(reader, toolchain='ido-5.3'):
    symbols = SimpleNamespace(resolve={'D_80100000': 0x80100000}.get, by_addr={0x80100004: SimpleNamespace(name='D_80100004')})
    return SimpleNamespace(is_rom=lambda proj: True, cfg=lambda proj: {'compiler': {'toolchain': toolchain, 'flags': ''}},
                           symbols=lambda pid: symbols, reader=lambda proj, fn: reader)


def test_the_values_are_read_from_the_functions_own_segment():
    fn, proj = {'name': 'speed_of', 'asm': IDO, 'vram': 0x80000000, 'id': 1, 'unit': ''}, {'id': 1, 'arch': 'mips', 'big_endian': 1}
    short = struct.pack('>4h', 7, 0, -30, 99)

    def reader(address, size):  # only eight bytes are mapped
        return short[:size] if address == 0x80100000 and size <= 8 else None
    found = lai.read(network(reader), proj, fn)
    assert found == {'D_80100000': [0x80100000, short.hex()], 'D_80100004': [0x80100004, '']}
    assert 's16 sp4[3] = { 7, 0, -30 };' in lai.measured(network(reader), proj, fn, DRAFT)[0][1]
    assert lai.read(network(reader, 'gcc-2.7.2-kmc'), proj, fn) == {}
    assert lai.read(network(lambda *a: 1 / 0), proj, fn) == {}
    assert lai.read(SimpleNamespace(), proj, fn) == {}


def test_every_search_asks_for_it(monkeypatch):
    assert lai.FAMILY in local_experiments.FAMILIES
    monkeypatch.setattr('decompnet.app.draft_repairs.variants', lambda *a, **k: [])
    monkeypatch.setattr('decompnet.app.switch_tables.read', lambda *a: ())
    monkeypatch.setattr('decompnet.app.float_literal_words.read', lambda *a: {})
    monkeypatch.setattr('decompnet.app.draft_repairs.promoted_entry_repairs.scope', lambda *a: None)
    monkeypatch.setattr('decompnet.app.draft_repairs.capture_followup_repairs.callee_evidence', lambda *a: '')
    monkeypatch.setattr(lai, 'read', lambda *a: DATA)
    fn = {'name': 'speed_of', 'unit': '', 'vram': 0, 'asm': '', 'meta': None}
    generate = prove_chain.generator(SimpleNamespace(_context=lambda *a: None), {'id': 1, 'arch': 'mips'}, fn, [])
    assert any(family == lai.FAMILY and 'sp4[3] = { 7, 0, -30 }' in made for family, made in generate(DRAFT))
