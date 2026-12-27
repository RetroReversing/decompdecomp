import hashlib
from types import SimpleNamespace

from decompnet.app import capture_followup_repairs, linked_packed_selector_call

_SOURCE = """s32 decode(void *, s32, f32 *, f32 *, f32 *);
extern s32 table;
extern u8 *owner;
extern u8 *child_slot;
void scene(void) {
    s32 raw;
    u8 selector;
    void *saved;
    f32 x;
    f32 y;
    f32 z;
    u8 *dest;
    u8 *child;
    u8 *payload;

    child = *(u8 **)(owner + 0xC);
    child_slot = child;
    selector = **(u8 **)(payload + 0x44);
    dest = owner + 0x120;
    payload = child + 0x120;
    *(s32 *)(dest + 4) = (s32)&table;
    *(u8 *)(payload + 0x6A) = *(u8 *)(payload + 0x6A) + 1;
    saved = dest;
    child_slot = *(u8 **)(*(u8 **)(owner + 0xC) + 0xC);
    raw = (u32)selector << 24;
    decode(dest, selector, &x, &y, &z);
    apply(saved, x, y, z);
}
"""


def test_packed_selector_call_requires_linked_decoder_and_scene_globals(monkeypatch):
    monkeypatch.setattr(linked_packed_selector_call, '_selector_reader', lambda row: row['vram'] == 4)
    monkeypatch.setattr(linked_packed_selector_call, '_native', lambda _, addr: (1, 2, 3) if addr == 4 else None)
    addresses = {'owner': 1, 'child_slot': 2, 'table': 3}
    net = SimpleNamespace(symbols=lambda _: SimpleNamespace(resolve=addresses.get))
    rows = [{'name': 'decode', 'vram': 4}]
    store = SimpleNamespace(all=lambda *args: rows)
    cfg = {'compiler': {'toolchain': 'ido-5.3'}}
    args = (net, store, {'id': 1}, cfg, SimpleNamespace(big_endian=True), {'name': 'scene', 'vram': 5})

    facts = linked_packed_selector_call.evidence(*args, _SOURCE)
    family, child = capture_followup_repairs.variants(_SOURCE, 'scene', callees='\n'.join(facts))[0]
    assert family == linked_packed_selector_call.FAMILY
    assert child.index('payload = child + 0x120;') < child.index('selector = **')
    assert 'void decode(void *, RepairPackedSelector, f32 *, f32 *, f32 *);' in child
    assert 'RepairPackedSelector selector;' in child
    assert 'decode(dest, selector, &x, &y, &z);' in child
    assert 'apply(saved, x, y, z);' in child
    assert 'raw =' not in child
    assert not capture_followup_repairs._strip_evidence_markers(facts[0])

    addresses['table'] = 7
    assert not linked_packed_selector_call.evidence(*args, _SOURCE)
    addresses['table'] = 3
    rows[0]['vram'] = 7
    assert not linked_packed_selector_call.evidence(*args, _SOURCE)


def test_packed_selector_call_rejects_stale_or_escaping_operands():
    emit = linked_packed_selector_call.variants
    def facts(s):
        digest = hashlib.sha256(s.encode()).hexdigest()
        return f'/* decompdecomp packed selector call: {digest} */'

    assert not emit(_SOURCE + '\n', 'scene', '', facts(_SOURCE))
    assert not emit(_SOURCE, 'scene', 's32 decode();', facts(_SOURCE))
    escaped = _SOURCE.replace('apply(saved, x, y, z);', 'apply(saved, x, y, raw);')
    assert not emit(escaped, 'scene', '', facts(escaped))


_INDEXED_SOURCE = """M2C_UNK decode(void *, s32, f32 *, f32 *, f32 *);
extern M2C_UNK table;
extern u8 *owner;
extern void *child_slot;
void scene(void) {
    u8 raw;
    f32 x;
    f32 y;
    f32 z;
    u8 matrix_a[0x44];
    u8 matrix_b[0x40];
    u8 matrix_c[0x40];
    u8 selector;
    void *saved;
    void *dest;
    u8 *child;
    void *payload;

    child = M2C_FIELD(owner, M2C_UNK **, 0xC);
    child_slot = child;
    payload = child + 0x120;
    dest = owner + 0x120;
    selector = *(s32 *)(M2C_FIELD(payload, s32 *, 0x40) + M2C_FIELD(payload, u8 *, 0x6B));
    M2C_FIELD(dest, M2C_UNK **, 4) = &table;
    M2C_FIELD(payload, u8 *, 0x6B) = (u8) (M2C_FIELD(payload, u8 *, 0x6B) + 1);
    saved = dest;
    child_slot = M2C_FIELD(M2C_FIELD(owner, M2C_UNK **, 0xC), M2C_UNK **, 0x4);
    decode(dest, raw, &x, &y, &z);
    apply(saved, x, y, z);
}
"""


def test_indexed_packed_selector_preserves_byte_offset_and_order(monkeypatch):
    monkeypatch.setattr(linked_packed_selector_call, '_selector_reader', lambda row: row['vram'] == 4)
    monkeypatch.setattr(linked_packed_selector_call, '_native_indexed', lambda _, addr: (1, 2, 3) if addr == 4 else None)
    addresses = {'owner': 1, 'child_slot': 2, 'table': 3}
    net = SimpleNamespace(symbols=lambda _: SimpleNamespace(resolve=addresses.get))
    store = SimpleNamespace(all=lambda *args: [{'name': 'decode', 'vram': 4}])
    args = (net, store, {'id': 1}, {'compiler': {'toolchain': 'ido-5.3'}},
            SimpleNamespace(big_endian=True), {'name': 'scene', 'vram': 5})

    facts = linked_packed_selector_call.evidence(*args, _INDEXED_SOURCE)
    family, child = capture_followup_repairs.variants(_INDEXED_SOURCE, 'scene', callees='\n'.join(facts))[0]
    assert family == linked_packed_selector_call.FAMILY
    assert 'selector = ((const RepairPackedSelector *)M2C_FIELD(payload, void **, 0x40))' in child
    assert '[M2C_FIELD(payload, u8 *, 0x6B)];' in child
    assert 'child_slot = M2C_FIELD(M2C_FIELD(owner, M2C_UNK **, 0xC), M2C_UNK **, 0xC);' in child
    assert 'decode(dest, selector, &x, &y, &z);' in child
    assert 'apply(saved, x, y, z);' in child
    wrong_index = _INDEXED_SOURCE.replace('0x6B', '0x6A')
    assert not linked_packed_selector_call.evidence(*args, wrong_index)
